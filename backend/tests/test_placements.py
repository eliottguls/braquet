import datetime as dt

import pandas as pd
import pytest

from app import compositions
from app.engine import Engine
from test_engine import COMPTES, tables

D = dt.date


def make(isins, prices=None, today=D(2026, 1, 31), later=()):
    sup = [{"isin": i, "nom": n, "classe": "action", "cours_auto": "non", **kw} for i, n, kw in isins]
    ops = [{"date": D(2026, 1, 2), "id_compte": "PEA", "type": "dépôt", "montant": 100.0 * q} for q in [len(isins)]]
    ops += [{"date": D(2026, 1, 2), "id_compte": "PEA", "type": "achat", "isin": i, "quantite": 1, "prix_unitaire": 100, "montant": 100} for i, _, _ in isins]
    ops += list(later)
    return Engine(tables(comptes=COMPTES[:1], supports=sup, operations=ops), prices, today=today)


@pytest.mark.parametrize("k", compositions.INDICES)
def test_compositions_sum_to_100(k):
    c = compositions.INDICES[k]
    assert sum(c["pays"].values()) == pytest.approx(100, abs=0.1)
    assert sum(c["secteurs"].values()) == pytest.approx(100, abs=0.1)
    assert sum(c["top"].values()) < 100


def test_look_through_and_score():
    d = make([("FR0011871136", "S&P", {"ter": 0.0015}), ("FR0011871078", "Chine", {"ter": 0.0065})]).diversification()
    assert {x["nom"]: x["part"] for x in d["pays"]} == {"États-Unis": 50.0, "Chine": 50.0}
    tech = next(x["part"] for x in d["secteurs_reels"] if x["nom"] == "Technologie")
    assert tech == pytest.approx((34.86 + 13.46) / 2, abs=0.06)
    assert d["entreprises"][0] == {"nom": "Tencent", "part": 7.4} and d["nb_entreprises"] == 1005 and d["couverture"] == 100
    assert [c["points"] for c in d["note"]["criteres"]] == [3, 2, 2, 1] and d["note"]["points"] == 8


def test_overlapping_etfs_do_not_count_companies_twice():
    d = make([("FR0011871136", "S&P", {"ter": 0.0015}), ("LU1681043599", "Monde", {"ter": 0.0038})]).diversification()
    assert d["nb_entreprises"] == 1248


def test_no_score_when_funds_are_unknown():
    d = make([("FR0011871136", "S&P", {"ter": 0.0015}), ("X", "Fonds mystère", {"ter": 0.02, "zone": "Monde"})]).diversification()
    assert d["note"] is None and d["sans_detail"] == ["Fonds mystère"] and d["couverture"] == 50


def test_same_money_in_the_index():
    days = pd.date_range("2026-01-01", "2026-01-31")
    px = pd.DataFrame({"ticker": "CW8.PA", "date": days, "close_eur": [100.0 if d.day < 15 else 125.0 if d.day < 31 else 150.0 for d in days]})
    e = make([("A", "Titre", {})], px, later=[{"date": D(2026, 1, 20), "id_compte": "PEA", "type": "dépôt", "montant": 100}])
    h = e.holdings("TOUT")
    # 100 € à 100 puis 100 € à 125, revalorisés à 150
    assert h["equivalent"]["valeur"] == pytest.approx(150 + 120)
    assert h["valeur"] == 200 and h["verse"] == 200 and h["gain"] == 0
    assert h["equivalent"]["ecart"] == pytest.approx(-70) and h["especes"] == 100
    assert h["lignes"][0]["part"] == 50


def test_target_chosen_in_the_app():
    e = make([("A", "Titre", {})])
    assert e.rebalance(100)["cible_definie"] is False
    e.cible = {"Actions": 0.5, "Livrets": 0.5}
    r = e.rebalance(100)
    assert r["cible_definie"] and next(x["a_placer"] for x in r["lignes"] if x["classe"] == "Livrets") == 100


def test_accumulating_funds_are_named():
    d = make([("FR0011871078", "Chine", {"ter": 0.0065})]).dividends()
    assert d["reinvestis"] == ["Chine"] and d["titres_detenus"] == 1


@pytest.mark.parametrize("period", ["7J", "1M", "YTD", "TOUT"])
@pytest.mark.parametrize("taken", [None, D(2026, 1, 2)])
def test_same_gain_on_every_screen(period, taken):
    """Synthèse, Placements, Patrimoine et fiche du compte donnent le même gain."""
    days = pd.date_range("2026-01-01", "2026-01-31")
    px = pd.DataFrame({"ticker": "T.PA", "date": days, "close_eur": [90.0 + d.day for d in days]})
    acc = {**COMPTES[0], "reprise_au": taken}
    t = tables(comptes=[acc], supports=[{"isin": "A", "nom": "Titre", "ticker": "T.PA", "classe": "action", "cours_auto": "oui"}],
               operations=[{"date": D(2026, 1, 2), "id_compte": "PEA", "type": "dépôt", "montant": 100},
                           {"date": D(2026, 1, 2), "id_compte": "PEA", "type": "achat", "isin": "A", "quantite": 1, "prix_unitaire": 80, "montant": 80}])
    e = Engine(t, px, today=D(2026, 1, 31))
    g = e.holdings(period)["gain_periode"]
    assert g == e.summary("net", period)["origine"]["bourse"] == e.account_detail("PEA", period)["plus_value"]
    if period == "TOUT":
        assert g == pytest.approx(29 if taken else 41)   # repris le 02/01 à 92 €, ou acheté 80 €


@pytest.mark.parametrize("period", ["7J", "YTD", "TOUT"])
@pytest.mark.parametrize("taken", [None, D(2026, 1, 20)])
def test_home_shows_the_gain_since_the_start(period, taken):
    """Le total en Bourse de l'accueil est celui de Placements, quelle que soit la période et même si le compte est repris en route."""
    days = pd.date_range("2026-01-01", "2026-01-31")
    px = pd.DataFrame({"ticker": "T.PA", "date": days, "close_eur": [90.0 + d.day for d in days]})
    t = tables(comptes=[{**COMPTES[0], "reprise_au": taken}],
               supports=[{"isin": "A", "nom": "Titre", "ticker": "T.PA", "classe": "action", "cours_auto": "oui"}],
               operations=[{"date": D(2026, 1, 2), "id_compte": "PEA", "type": "dépôt", "montant": 100},
                           {"date": D(2026, 1, 2), "id_compte": "PEA", "type": "achat", "isin": "A", "quantite": 1, "prix_unitaire": 80, "montant": 80}])
    e = Engine(t, px, today=D(2026, 1, 31))
    o = e.summary("net", period)["origine"]
    assert o["bourse_total"] == e.holdings(period)["gain"]
    if taken is None:
        assert o["bourse_total"] == pytest.approx(41)
