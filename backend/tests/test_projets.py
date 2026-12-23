import datetime as dt

import pandas as pd
import pytest

from app.engine import Engine
from test_engine import tables

D = dt.date
C = [{"id_compte": "CC", "nom": "Courant", "type": "Compte courant"}, {"id_compte": "PEA", "nom": "PEA", "type": "PEA"}]


def build(months=4, today=D(2026, 5, 10), hyp=()):
    """Chaque mois : 2 000 € reçus, 1 500 € dépensés, 200 € envoyés au PEA."""
    mv, ops = [], [{"date": D(2025, 12, 31), "id_compte": "PEA", "type": "dépôt", "montant": 1000}]
    for m in range(1, months + 1):
        mv += [{"date": D(2026, m, 2), "id_compte": "CC", "libelle": "VIR SALAIRE", "montant": 2000},
               {"date": D(2026, m, 5), "id_compte": "CC", "libelle": "CB LOYER", "montant": -1500},
               {"date": D(2026, m, 7), "id_compte": "CC", "libelle": "VIR PEA", "montant": -200, "categorie": "Épargne"}]
        ops.append({"date": D(2026, m, 7), "id_compte": "PEA", "type": "dépôt", "montant": 200})
    return Engine(tables(comptes=C, mouvements=mv, operations=ops, hypotheses=[{"cle": k, "valeur": v} for k, v in hyp],
                         soldes=[{"date": D(2025, 12, 31), "id_compte": "CC", "solde": 500}, {"date": D(2026, months, 28), "id_compte": "CC", "solde": 500 + 300 * months}]), today=today)


def test_habits_are_read_from_real_months():
    h = build().saving_habits()
    assert h["epargne"] == pytest.approx(500) and h["place"] == pytest.approx(200) and h["depenses"] == pytest.approx(1500)


def test_current_account_does_not_grow_with_the_market():
    e = build(hyp=[("inflation", 0.0), ("volatilite_actions", 0.0), ("rendement_actions", 0.05)])
    p = e.projection(epargne=0, place=0)
    assert p["en_bourse"] == 1800 and p["compte_courant"] == 1700
    assert p["serie"][10]["p50"] == pytest.approx(1700 + 1800 * 1.05 ** 10, abs=0.02)
    assert e.projection(epargne=300, place=0)["serie"][1]["p50"] == pytest.approx(1700 + 3600 + 1800 * 1.05, abs=0.02)
    assert e.projection(epargne=100, place=500)["place"] == 100      # on ne place pas plus que ce qu'on met de côté


def test_projection_defaults_to_habits_and_uses_real_spending():
    p = build().projection()
    assert (p["epargne"], p["place"], p["source"]) == (500, 200, "habitudes")
    assert p["cible"] == pytest.approx(1500 * 12 / 0.04)


def test_projects_created_in_the_app():
    e = build()
    e.projets = [{"id": "a", "nom": "Vélo", "cible": 1000, "date": "2026-11-10", "versement": 50, "reserve": 400, "comptes": []},
                 {"id": "b", "nom": "Maison", "cible": 5000, "date": None, "versement": 0, "reserve": 0, "comptes": ["PEA"]}]
    d = e.goals()
    v, m = d["objectifs"]
    assert v["actuel"] == 400 and v["versement_necessaire"] == 100 and v["statut"] == "En retard" and v["rendement_vise"] == 0
    assert m["actuel"] == 1800 and m["rendement_vise"] == 5 and d["reserve"] == 400 and d["disponible"] == 1700


def test_monthly_report_adds_up():
    r = build().monthly_report("2026-04")
    assert r["variation"] == pytest.approx(500) and r["mis_de_cote"] == pytest.approx(500) and r["bourse"] == 0
    b = r["budget"]
    assert (b["recu"], b["depense"], b["reste"], b["autres_mouvements"]) == (2000, 1500, 500, 0)
    assert r["debut"] + r["mis_de_cote"] + r["bourse"] == pytest.approx(r["fin"])
    assert b["plus_gros"][0]["montant"] == 1500


def test_report_defaults_to_the_last_full_month():
    r = build().monthly_report()
    assert r["mois"] == "2026-04" and not r["en_cours"]
    assert build().monthly_report("2026-05")["en_cours"]


def test_one_off_purchase_lowers_the_average():
    e = build()
    e.t["mouvements"].loc[len(e.t["mouvements"])] = {"date": D(2026, 3, 20), "id_compte": "CC", "libelle": "CB VELO", "montant": -2400.0}
    assert Engine(e.t, today=D(2026, 5, 10)).saving_habits()["depenses"] == pytest.approx((1500 * 2 + 3900) / 3)
