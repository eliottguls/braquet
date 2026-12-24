import datetime as dt

import pandas as pd
import pytest

from app.engine import Engine
from test_engine import tables

D = dt.date
T = D(2026, 6, 30)


def build(projets, regles=None, hyp=()):
    """2 000 € sur le compte courant, 1 000 € en Bourse : 600 € de A, 400 € de B."""
    e = Engine(tables(comptes=[{"id_compte": "C", "nom": "Courant", "type": "Compte courant"}, {"id_compte": "P", "nom": "PEA", "type": "PEA"}],
                      soldes=[{"date": D(2026, 1, 1), "id_compte": "C", "solde": 2000.0}],
                      supports=[{"isin": i, "nom": i, "classe": "action", "cours_auto": "non"} for i in "AB"],
                      operations=[{"date": D(2026, 1, 1), "id_compte": "P", "type": "dépôt", "montant": 1000.0},
                                  {"date": D(2026, 1, 1), "id_compte": "P", "type": "achat", "isin": "A", "quantite": 6, "prix_unitaire": 100, "montant": 600.0},
                                  {"date": D(2026, 1, 1), "id_compte": "P", "type": "achat", "isin": "B", "quantite": 4, "prix_unitaire": 100, "montant": 400.0}],
                      hypotheses=[{"cle": k, "valeur": v} for k, v in hyp]), today=T)
    e.projets, e.strategie = projets, regles or {}
    return e


def pocket(**kw):
    return {"id": "x", "nom": "Poche", "cible": None, "date": None, "versement": 0, "reserve": 0, "comptes": [], "placements": 0, "bourse": None, "securiser": 0, **kw}


def test_pockets_share_the_money_without_counting_it_twice():
    s = build([pocket(id="a", reserve=500, placements=40), pocket(id="b", placements=60)]).strategy()
    assert [(p["sur"], p["en_bourse"], p["part"]) for p in s["poches"]] == [(500, 400, 44), (0, 600, 100)]
    assert s["sans_poche"] == {"sur": 1500, "en_bourse": 0}


def test_monthly_transfer_moves_towards_the_chosen_share():
    # 1 000 € dont 400 en Bourse, 60 % voulus : le versement suit les 60 %, et 200 € déjà là restent à placer
    s = build([pocket(reserve=600, placements=40, bourse=60, versement=100)]).strategy()
    assert (s["mois"]["bourse"], s["mois"]["une_fois"], s["ecart_bourse"]) == (60, 200, 200)
    # déjà au-dessus de la part voulue : rien de plus à placer d'un coup, et rien à vendre
    s = build([pocket(reserve=600, placements=40, bourse=20, versement=100)]).strategy()
    assert s["mois"] == {**s["mois"], "bourse": 20, "sur": 80, "une_fois": 0}
    # l'argent en Bourse sans poche ne remplace pas celui des poches
    s = build([pocket(reserve=1000, bourse=5, versement=100)]).strategy()
    assert (s["mois"]["bourse"], s["mois"]["une_fois"]) == (5, 50)


def test_transfer_is_split_between_lines_in_whole_shares():
    s = build([pocket(placements=100, bourse=100, versement=500)], {"lignes": {"A": 50, "B": 50}}).strategy()
    r = {x["isin"]: x for x in s["lignes"]}
    assert r["A"]["achat"] == 150 and r["A"]["parts"] == 1 and r["B"]["achat"] == 350 and r["B"]["parts"] == 3
    assert next(c for c in s["controles"] if c["nom"] == "Lignes")["ok"] is False


def test_no_stock_means_no_risk():
    e = build([], hyp=[("volatilite_actions", 0.15)])
    o = e.pocket_odds(1000, 100, 12, 0.0, target=2200)
    assert (o["p10"], o["p50"], o["p90"], o["chance"], o["perte"]) == (2200, 2200, 2200, 100, 0)
    risky = e.pocket_odds(1000, 100, 12, 1.0, target=2200)
    assert risky["p10"] < 2200 < risky["p90"] and 0 < risky["perte"] < 100


def test_safe_rate_is_used():
    e = build([], {"taux_sur": 2})
    assert e.pocket_odds(1000, 0, 12, 0.0)["p50"] == pytest.approx(1020)


def test_share_goes_down_before_the_date():
    e = build([pocket(reserve=1000, bourse=80, securiser=2, date="2027-06-30")])
    p = e.strategy()["poches"][0]
    assert p["mois_restants"] == 12 and p["part_visee"] == 40      # à mi-chemin des 2 dernières années
    late, flat = e.pocket_odds(1000, 0, 12, 0.8, 2), e.pocket_odds(1000, 0, 12, 0.8, 0)
    assert late["p90"] - late["p10"] < flat["p90"] - flat["p10"]


def test_pocket_without_target_and_same_amount_as_projects_page():
    e = build([pocket(reserve=500, placements=50, bourse=100, versement=50)])
    g = e.goals()["objectifs"][0]
    assert g["statut"] == "Sans cible" and g["actuel"] == e.strategy()["poches"][0]["actuel"] == 1000


def test_reached_pocket_stops_asking_for_money():
    s = build([pocket(reserve=500, cible=400, versement=100, bourse=0)]).strategy()
    assert s["poches"][0]["atteint"] and s["mois"]["total"] == 0


def test_warns_when_money_is_promised_twice():
    s = build([pocket(reserve=2500)]).strategy()
    assert [c["nom"] for c in s["controles"] if not c["ok"]] == ["Argent réservé"]


def test_needed_transfer_really_reaches_the_target():
    e = build([])
    assert e.pocket_odds(1000, 0, 10, 0.0, target=2000)["besoin"] == 100
    need = e.pocket_odds(1000, 50, 60, 0.6, target=12000)["besoin"]
    assert e.pocket_odds(1000, need + 0.01, 60, 0.6, target=12000)["chance"] == 80
