import datetime as dt

import pytest
from fastapi import HTTPException

from app import main, poches
from test_strategie import build, pocket


def plan(*ps, **kw):
    base = {"salaire": 2000, "depenses": 1500, "prime": 0, "prime_mois": 6, "prime_poche": None, "reste_poche": None, "annee": 2026, "mois_actuel": 1}
    return {**base, **kw, "poches": [{"nom": p["id"], "debut": 0.0, "cible": 1200.0, "mois": 12, "versement": 100.0, "taux": 0.0, "ferme": False, "pause": False, **p} for p in ps]}


def run(p, **change):
    return poches.calculer(p, change or None)


def test_amount_or_date_changes_the_transfer():
    assert run(plan({"id": "a", "cible": 2400}), id="a", champ="cible")["poches"][0]["versement"] == 200
    assert run(plan({"id": "a", "mois": 24}), id="a", champ="mois")["poches"][0]["versement"] == 50


def test_transfer_changes_the_date_or_the_amount_when_the_date_is_fixed():
    assert run(plan({"id": "a", "versement": 300}), id="a", champ="versement")["poches"][0]["mois"] == 4
    r = run(plan({"id": "a", "versement": 300, "ferme": True}), id="a", champ="versement")["poches"][0]
    assert (r["mois"], r["cible"]) == (12, 3600)
    assert run(plan({"id": "a", "versement": 0}), id="a", champ="versement")["poches"][0]["mois"] == poches.LIMITE


def test_return_reduces_the_transfer():
    r = run(plan({"id": "a", "debut": 1000, "cible": 2000, "taux": 3}), id="a", champ="taux")
    p = r["poches"][0]
    assert 0 < p["versement"] < 1000 / 12
    assert poches.futur(r, p, p["versement"], 12) == pytest.approx(2000, abs=0.1)


def test_yearly_bonus_falls_in_its_month():
    # de février à janvier : une seule prime, en juin
    r = run(plan({"id": "a"}, prime=600, prime_poche="a"), champ="prime")
    assert r["poches"][0]["versement"] == 50
    r = run(plan({"id": "a", "mois": 5}, prime=600, prime_poche="a"), champ="prime")
    assert r["poches"][0]["versement"] == 120
    r = run(plan({"id": "a", "mois": 4}, prime=600, prime_poche="a"), champ="prime")
    assert r["poches"][0]["versement"] == 300


def test_first_pocket_is_served_first_and_the_late_one_catches_up():
    # 500 € par mois pour 400 + 400 : b reçoit 100, puis tout quand a est finie
    r = run(plan({"id": "a", "cible": 2400, "mois": 6, "versement": 400}, {"id": "b", "cible": 2400, "mois": 6, "versement": 400}))
    a, b = (p["bilan"] for p in r["poches"])
    assert r["ecart"] == -300 and a["tenu"] and a["atteint"] == 6
    assert not b["tenu"] and b["atteint"] == 10 and b["retard_rattrape"]


def test_free_money_can_go_to_the_fixed_date_pocket():
    ps = {"id": "r", "ferme": True, "cible": 1200}
    assert run(plan(ps))["poches"][0]["bilan"]["obtenu"] == 1200
    assert run(plan(ps, reste_poche="r"))["poches"][0]["bilan"]["obtenu"] == 6000


def test_paused_pocket_asks_for_nothing():
    r = run(plan({"id": "a"}, {"id": "b", "pause": True, "versement": 900}))
    assert r["demande"] == 100 and r["ecart"] == 400 and r["poches"][1]["bilan"] is None


def test_phases_follow_the_dates():
    r = run(plan({"id": "a", "mois": 6}, {"id": "b", "mois": 12, "versement": 50}))
    assert [(x["de"], x["a"], x["total"]) for x in r["phases"]] == [(0, 6, 150), (6, 12, 50)]


def test_same_amounts_as_the_projects_page():
    e = build([pocket(cible=5000, date="2028-06-30", reserve=1000, taux=2, ailleurs=300)])
    p = e.pocket_plan()
    assert p["poches"][0]["debut"] == 1300 and p["poches"][0]["mois"] == 24
    r = poches.calculer(p, {"champ": "tout"})["poches"][0]
    g = e.goals()["objectifs"][0]
    assert g["actuel"] == 1300 and g["versement_necessaire"] == pytest.approx(r["versement"], abs=0.01)
    s = e.strategy()
    assert s["poches"][0]["actuel"] == 1300 and s["sans_poche"]["sur"] == 1000      # l'argent d'ailleurs n'est pas pris sur les comptes


def test_money_elsewhere_does_not_distort_the_stock_share():
    s = build([pocket(reserve=600, placements=40, bourse=60, versement=100, ailleurs=5000)]).strategy()
    assert s["poches"][0]["part"] == 40 and s["ecart_bourse"] == 200


def test_paused_pocket_is_paused_everywhere():
    e = build([pocket(cible=5000, versement=100, pause=True)])
    assert e.strategy()["mois"]["total"] == 0 and e.goals()["versements"] == 0


def test_transfers_are_compared_with_the_chosen_budget():
    e = build([pocket(cible=5000, versement=600)])
    e.plan = {"salaire": 2000, "depenses": 1500}
    c = next(c for c in e.strategy()["controles"] if c["nom"] == "Versements")
    assert not c["ok"] and "500 € possibles" in c["texte"]


def test_save_keeps_the_rest_of_the_pocket(monkeypatch):
    e = build([pocket(id="a", reserve=500, couleur=3), pocket(id="b", bourse=50)])
    conf = {"projets": e.projets, "banque": {"x": 1}}
    saved = {}
    monkeypatch.setattr(main, "engine", lambda: e)
    monkeypatch.setattr(main.db, "read_settings", lambda: dict(conf))
    monkeypatch.setattr(main.db, "write_settings", saved.update)
    j = lambda i, **k: {"id": i, "cible": 2000, "mois": 14, "versement": 90, "taux": 1.5, **k}  # noqa: E731
    body = main.PlanBody(salaire=2000, depenses=1500, poches=[j("b"), j("a", ferme=True)], change={"champ": "cible", "id": "a"})
    main.pockets_compute(body)
    assert saved == {}                                      # le calcul en direct n'écrit rien
    main.pockets_save(body)
    b, a = saved["projets"]
    assert (a["reserve"], a["couleur"], a["date"], a["taux"], a["ferme"]) == (500, 3, "2027-08-31", 1.5, True)
    assert b["bourse"] == 50 and "taux" not in b and saved["banque"] == {"x": 1} and saved["plan"]["salaire"] == 2000
    with pytest.raises(HTTPException):
        main.pockets_compute(main.PlanBody(salaire=1, depenses=1, poches=[j("a")]))


def test_months_are_calendar_months():
    assert main._fin_de_mois(dt.date(2026, 12, 23), 32) == "2029-08-31"


def test_bonus_only_changes_the_pockets_concerned():
    p = plan({"id": "a", "versement": 77}, {"id": "b"}, {"id": "c"}, prime=600, prime_poche="b")
    r = run(p, champ="prime_poche", ancien="c")
    assert [x["versement"] for x in r["poches"]] == [77, 50, 100]


def test_repeating_pocket_starts_again_after_each_purchase():
    # 1 200 € dans 6 mois avec 600 € déjà là, puis tous les 12 mois : 100 € par mois avant et après
    r = run(plan({"id": "v", "debut": 600, "mois": 6, "versement": 100, "tous_les": 12}, {"id": "m", "cible": 12000, "mois": 24, "versement": 400}))
    v, m = r["poches"]
    assert (v["bilan"]["atteint"], v["bilan"]["tenu"], v["suite"]) == (6, True, 100)
    assert [f["total"] for f in r["phases"]] == [500, 500]          # la poche demande encore après son premier achat
    # 500 € possibles : l'autre poche n'en récupère jamais plus de 400
    assert m["bilan"]["atteint"] == 30
    sans = run(plan({"id": "v", "debut": 600, "mois": 6, "versement": 100}, {"id": "m", "cible": 12000, "mois": 24, "versement": 400}))
    assert sans["poches"][1]["bilan"]["atteint"] < 30


def test_past_date_of_a_repeating_pocket_moves_on():
    e = build([])
    n = lambda **k: e.prochaine(pocket(**k))  # noqa: E731
    jour = (e.today - dt.timedelta(days=40)).date()
    assert n(date=jour.isoformat()) == jour.isoformat() and n() is None
    assert n(date=jour.isoformat(), tous_les=12)[:4] == str(jour.year + 1)
