import pytest

from app import propositions as P
from test_strategie import build, pocket


def donnees(**kw):
    base = {"comptes": {"Compte courant": 30000.0, "Livret A": 10000.0}, "salariale": 0.0, "depenses": 1000.0, "capacite": 500.0, "prime": 0.0, "proches": 1500.0,
            "bourse": 4000.0, "pea_verse": 4000.0, "rendement": 5.0, "volatilite": 15.0,
            "poches": [{"id": "l", "nom": "Retraite", "cible": 100000.0, "date": "2056-01-01", "mois": 360, "bourse": 4000.0, "ailleurs": 0.0, "ferme": True},
                       {"id": "v", "nom": "Voiture", "cible": 9000.0, "date": "2028-01-01", "mois": 24, "bourse": 0.0, "ailleurs": 0.0, "ferme": False},
                       {"id": "m", "nom": "Maison", "cible": 30000.0, "date": "2034-01-01", "mois": 96, "bourse": 0.0, "ailleurs": 0.0, "ferme": False}]}
    return {**base, **kw}


@pytest.mark.parametrize("options", [{}, {"or": True, "or_physique": True, "scpi": True, "paris": True, "crypto": True}, {"rattache": True}, {"lep": True}])
@pytest.mark.parametrize("comptes", [{"Compte courant": 30000.0, "Livret A": 10000.0}, {"Compte courant": 2000.0}, {"Compte courant": 90000.0, "Livret A": 22950.0, "LDDS": 500.0}])
def test_every_euro_is_placed_once(options, comptes):
    for s in P.calculer(donnees(comptes=comptes), options)["scenarios"]:
        argent = sum(comptes.values())
        assert sum(m["montant"] for m in s["maintenant"]) == pytest.approx(argent, abs=0.1)
        assert sum(m["montant"] for m in s["mouvements"]) == pytest.approx(0, abs=5)
        assert s["total"] == pytest.approx(argent + 4000, abs=0.1)                       # avec la Bourse déjà détenue
        assert sum(m["montant"] for m in s["chaque_mois"]) == pytest.approx(500, abs=0.1)


def test_near_goals_come_first_and_stay_out_of_the_market():
    for s in P.calculer(donnees(), None)["scenarios"]:
        assert [p["nom"] for p in s["poches"]] == ["Voiture", "Maison", "Retraite"]
        v = s["poches"][0]
        assert (v["ajout"], v["part_actions"], v["fait"]) == (9000, 0, True)
        assert s["securite"]["montant"] == 3000


def test_share_in_stocks_grows_with_time_and_profile():
    a = [[float(P.part_actions(p, n)) for n in (2, 6, 12, 30)] for p in P.PROFILS]
    assert all(x == sorted(x) and x[0] == 0 for x in a)
    assert all(i <= j <= k for i, j, k in zip(*a))


def test_limits_of_each_account():
    s = P.calculer(donnees(comptes={"Compte courant": 90000.0}), {"rattache": True})["scenarios"][2]
    ou = {}
    for m in s["maintenant"]:
        ou[m["compte"]] = ou.get(m["compte"], 0) + m["montant"]
    assert "LDDS" not in ou and ou["Livret A"] <= 22950 and ou["PEA"] <= 16000.01            # 20 000 € moins 4 000 déjà versés
    libre = P.calculer(donnees(comptes={"Compte courant": 90000.0}), {"rattache": False})["scenarios"][2]
    assert any(m["compte"] == "LDDS" for m in libre["maintenant"])
    per = P.calculer(donnees(), {"tranche": 41})["scenarios"][1]
    assert any(m["compte"] == "PER" for m in per["chaque_mois"])


def test_gold_never_goes_into_the_pea():
    for physique, compte in ((True, "Pièces ou lingots"), (False, "Assurance-vie")):
        s = P.calculer(donnees(), {"or": True, "or_physique": physique})["scenarios"][1]
        assert {m["compte"] for m in s["maintenant"] + s["chaque_mois"] if m["classe"] == "or"} == {compte}


def test_monthly_amount_reaches_the_goal_eight_times_out_of_ten():
    m = P.calculer(donnees(capacite=5000.0), None)["scenarios"][1]["poches"][1]
    assert m["manque"] == 0 and 75 <= m["resultat"]["chance"] <= 90


def test_known_mixes_add_up_and_stocks_move_the_most():
    assert all(abs(sum(m["poids"].values()) - 100) < 0.01 for m in P.RECETTES)
    r = {m["nom"]: m for m in P.calculer(donnees(), None)["recettes"]["liste"]}
    assert r["100 % actions monde"]["chute"] == 40 and r["Portefeuille permanent"]["mauvais"] > r["100 % actions monde"]["mauvais"]


def test_engine_gathers_accounts_pockets_and_budget():
    e = build([pocket(id="a", nom="Long", cible=50000, date="2050-01-01", placements=100, ferme=True)])
    e.plan = {"salaire": 1500, "depenses": 500}
    s = e.investment_scenarios()["scenarios"][0]
    assert (s["a_placer"], s["total"], s["capacite"]) == (2000, 3000, 1000)
    assert build([]).investment_scenarios()["vide"]


def test_repeating_expense_is_saved_monthly_and_leaves_the_cash_to_other_goals():
    d = donnees()
    d["poches"].append({"id": "b", "nom": "Vélo", "cible": 4000.0, "date": "2032-07-01", "mois": 78, "bourse": 0.0, "ailleurs": 0.0, "ferme": False, "tous_les": 78})
    for s in P.calculer(d, None)["scenarios"]:
        v = next(p for p in s["poches"] if p["nom"] == "Vélo")
        assert v["ajout"] == 0 and 35 < v["versement"] < 60


def test_chosen_scenario_is_copied_into_the_pockets_and_can_be_undone(monkeypatch):
    from app import main
    conf = {"projets": [pocket(id="v", nom="Voiture", cible=1500, date="2029-01-01", reserve=100, versement=10), pocket(id="r", nom="Retraite", cible=50000, date="2060-01-01", placements=100, ferme=True)],
            "strategie": {"taux_sur": 0}, "banque": {"x": 1}}
    avant = [dict(x) for x in conf["projets"]]

    def moteur():
        e = build(conf["projets"])
        e.plan = {"salaire": 1500, "depenses": 100}
        return e

    def ecrit(c):
        conf.clear()
        conf.update(c)
    monkeypatch.setattr(main, "engine", moteur)
    monkeypatch.setattr(main.db, "read_settings", lambda: {**conf, "projets": [dict(x) for x in conf["projets"]]})
    monkeypatch.setattr(main.db, "write_settings", ecrit)
    s = next(x for x in moteur().investment_scenarios()["scenarios"] if x["id"] == "equilibre")
    main.scenario_apply(main.ScenarioBody(profil="equilibre"))
    v, r = conf["projets"]
    pv, pr = (next(p for p in s["poches"] if p["id"] == i) for i in "vr")
    assert (v["reserve"], v["versement"], v["bourse"]) == (pv["ajout"], pv["versement"], 0)
    assert (r["versement"], r["bourse"], r["securiser"]) == (pr["versement"], 70, 10)
    assert (v["cible"], v["date"]) == (1500, "2029-01-01") and conf["strategie"]["taux_sur"] == P.LIVRETS["Livret A"][0]
    main.scenario_undo()
    assert conf["projets"] == avant and conf["strategie"]["taux_sur"] == 0 and "avant_scenario" not in conf and conf["banque"] == {"x": 1}


def test_paused_pocket_is_left_out():
    e = build([pocket(id="a", nom="A", cible=500, date="2030-01-01"), pocket(id="b", nom="B", cible=500, date="2030-01-01", pause=True)])
    e.plan = {"salaire": 1500, "depenses": 500}
    assert [p["nom"] for p in e.investment_scenarios()["scenarios"][0]["poches"]] == ["A"]
