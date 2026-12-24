import pandas as pd
import pytest

from app import economies
from tests.test_recurrents import _engine


def _rows():
    rows = [{"date": "2025-10-15", "id_compte": "A", "libelle": "CARTE 14/10 PHARMACIE X", "montant": -5.0}]
    for m in pd.period_range("2025-11", "2026-10", freq="M"):
        rows += [{"date": f"{m}-05", "id_compte": "A", "libelle": "CARTE SPOTIFY P1", "montant": -10.0},
                 {"date": f"{m}-09", "id_compte": "A", "libelle": "F COTISATION OFFRE TEST", "montant": -2.0},
                 {"date": f"{m}-04", "id_compte": "A", "libelle": "PRLV LOYER AGENCE", "montant": -400.0},
                 {"date": f"{m}-{10 + m.month}", "id_compte": "A", "libelle": "CARTE 10/01 BURGER DEMO", "montant": -20.0},
                 {"date": f"{m}-03", "id_compte": "A", "libelle": "CARTE 02/01 RESTAURANT ENTRE VILLE", "montant": -20.0 - 40 * (m.month % 3)}]
    rows += [{"date": f"2026-0{m}-19", "id_compte": "A", "libelle": "CARTE APPLE.COM/BILL", "montant": -35.0} for m in range(1, 6)]     # arrêté en mai
    rows += [{"date": "2026-08-03", "id_compte": "A", "libelle": "CARTE 02/08 DECATHLON", "montant": -900.0},
             {"date": "2026-09-03", "id_compte": "A", "libelle": "CARTE 02/09 MYSTERE SARL", "montant": -33.0},
             {"date": "2026-11-03", "id_compte": "A", "libelle": "CARTE 02/11 BURGER DEMO", "montant": -500.0}]
    return rows


def test_each_expense_counts_once_over_twelve_full_months():
    r = _engine(_rows()).savings_leads()
    assert (r["du"], r["au"], r["mois"]) == ("2025-11", "2026-10", 12)
    assert [p["id"] for p in r["pistes"]] == ["repas"]               # ni la cantine, ni l'achat exceptionnel, ni le mois en cours
    p = r["pistes"][0]
    assert (p["nb"], p["total"], p["par_mois"], p["panier"]) == (12, 240, 20, 20)
    assert [o["gain"] for o in p["options"]] == [0, 60, 120]
    assert {a["nom"]: (a["par_an"], a["depart"]) for a in r["abonnements"]} == {"Spotify": (120, False), "Cotisation Offre Test": (24, True)}
    assert (r["non_reconnu"]["nb"], r["non_reconnu"]["total"]) == (1, 33)


def test_shorter_history_is_brought_back_to_a_year_and_too_short_is_empty():
    rows = [x for x in _rows() if x["date"] >= "2026-04"]            # avril, premier mois relevé, est écarté
    r = _engine(rows).savings_leads()
    assert (r["mois"], r["pistes"][0]["total"], r["pistes"][0]["par_an"]) == (6, 120, 240)
    assert _engine([x for x in rows if x["date"] >= "2026-08"]).savings_leads()["vide"]
    assert _engine([]).savings_leads()["vide"]


@pytest.mark.parametrize("lib,cat,sub,m,attendu", [
    ("CARTE 01/02 RELAIS VILLE", None, None, 80, "carburant"), ("CARTE 01/02 RELAIS VILLE", None, None, 12, None),
    ("CARTE 01/02 E LECLERC", None, None, 60, "courses"), ("CARTE LECLERC STATION", None, None, 60, "carburant"),
    ("CARTE CAFÉ DU PORT", "Loisirs", "Loisirs quotidien", 9, "repas"), ("CARTE BARBIER", None, None, 20, None),
    ("CARTE BARBIER", "À catégoriser", float("nan"), 20, None),
    ("CARTE PIZZA ROMA", "Vacances", "Vacances globales", 20, "hors"), ("CARTE BOUTIQUE X", "Loisirs", "Loisirs quotidien", 9, "sorties"),
    ("CARTE X", "Charges", "Bricolage", 20, "hors"), ("CARTE X", "Loisirs", "Vélo", 20, "sport"), ("CARTE X", "Loisirs", "Vélo", 2000, "hors")])
def test_theme(lib, cat, sub, m, attendu):
    assert economies.theme(lib, cat, sub, m) == attendu


def test_idle_cash_keeps_two_months_of_expenses():
    e = economies._especes(10000, 1000)
    assert (e["libre"], e["garde"], e["gain"]) == (8000, 2000, 136)
    assert economies._especes(2100, 1000) is None and economies._especes(90000, 1000)["libre"] == 22900
    e = economies._especes(20000, 1000, 22300)                      # livret presque plein : seulement la place qui reste
    assert (e["libre"], e["dort"]) == (600, 17400)
