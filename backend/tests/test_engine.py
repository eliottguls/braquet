import datetime as dt

import pandas as pd
import pytest

from app.engine import Engine, credit_crd, xirr
from app.importer import SPECS


def tables(**kw):
    t = {k: pd.DataFrame(columns=[c[0] for c in s["cols"]] + ["_ligne"]) for k, s in SPECS.items()}
    for k, rows in kw.items():
        df = pd.DataFrame(rows)
        df["_ligne"] = range(2, len(df) + 2)
        for c in t[k].columns:
            if c not in df:
                df[c] = None
        t[k] = df[t[k].columns]
    return t


D = dt.date
COMPTES = [
    {"id_compte": "PEA", "nom": "PEA", "type": "PEA", "poche": "Maison"},
    {"id_compte": "LA", "nom": "Livret A", "type": "Livret A", "poche": "Sécurité"},
    {"id_compte": "PRET", "nom": "Prêt", "type": "Crédit"},
]
SUPPORTS = [{"isin": "X1", "ticker": "X1.PA", "nom": "ETF", "classe": "action", "cours_auto": "oui"}]


def test_pru_realized_and_implicit_deposit():
    t = tables(comptes=COMPTES[:1], supports=SUPPORTS, operations=[
        {"date": D(2026, 1, 2), "id_compte": "PEA", "type": "achat", "isin": "X1", "quantite": 10, "prix_unitaire": 100, "montant": 1000, "frais": 2},
        {"date": D(2026, 2, 2), "id_compte": "PEA", "type": "achat", "isin": "X1", "quantite": 10, "prix_unitaire": 120, "montant": 1200, "frais": 2},
        {"date": D(2026, 3, 2), "id_compte": "PEA", "type": "vente", "isin": "X1", "quantite": 5, "prix_unitaire": 130, "montant": 650, "frais": 1},
    ])
    e = Engine(t, today=D(2026, 3, 31))
    a = e.accounts["PEA"]
    pos = a.positions["X1"]
    assert pos["qty"] == pytest.approx(15)
    pru = 2204 / 20
    assert pos["cost"] == pytest.approx(2204 - pru * 5)
    assert a.realized == pytest.approx(649 - pru * 5)
    # aucun dépôt saisi : les achats sont financés par des versements implicites
    assert a.implicit_deposits == pytest.approx(2204)
    # valeur = liquidités (649) + 15 × dernier prix connu (130)
    assert a.value.iloc[-1] == pytest.approx(649 + 15 * 130)


def test_prices_cache_overrides_transaction_price():
    t = tables(comptes=COMPTES[:1], supports=SUPPORTS, operations=[
        {"date": D(2026, 1, 2), "id_compte": "PEA", "type": "dépôt", "montant": 1000},
        {"date": D(2026, 1, 2), "id_compte": "PEA", "type": "achat", "isin": "X1", "quantite": 10, "prix_unitaire": 100, "montant": 1000},
    ])
    prices = pd.DataFrame({"ticker": ["X1.PA"] * 2, "date": pd.to_datetime(["2026-01-02", "2026-01-20"]),
                           "close_eur": [100.0, 110.0]})
    e = Engine(t, prices, today=D(2026, 1, 31))
    assert e.accounts["PEA"].value.iloc[-1] == pytest.approx(1100)
    twr, _ = e.twr([e.accounts["PEA"]], e.period_start("TOUT"))
    assert twr == pytest.approx(0.10, abs=1e-9)
    v = e.variation([e.accounts["PEA"]], e.period_start("TOUT"))
    assert v["plus_value"] == pytest.approx(100)


def test_twr_ignores_deposits():
    t = tables(comptes=COMPTES[:1], supports=SUPPORTS, operations=[
        {"date": D(2026, 1, 1), "id_compte": "PEA", "type": "dépôt", "montant": 1000},
        {"date": D(2026, 1, 1), "id_compte": "PEA", "type": "achat", "isin": "X1", "quantite": 10, "prix_unitaire": 100, "montant": 1000},
        {"date": D(2026, 2, 1), "id_compte": "PEA", "type": "dépôt", "montant": 5000},
    ])
    prices = pd.DataFrame({"ticker": ["X1.PA"] * 2, "date": pd.to_datetime(["2026-01-01", "2026-01-15"]),
                           "close_eur": [100.0, 120.0]})
    e = Engine(t, prices, today=D(2026, 2, 28))
    twr, _ = e.twr([e.accounts["PEA"]], e.period_start("TOUT"))
    assert twr == pytest.approx(0.20, abs=1e-9)


def test_soldes_and_net_view_with_credit():
    t = tables(comptes=COMPTES, soldes=[
        {"date": D(2026, 1, 31), "id_compte": "LA", "solde": 1000},
        {"date": D(2026, 2, 28), "id_compte": "LA", "solde": 1500},
    ], credits=[{"id_compte": "PRET", "montant": 1200, "taux": 0.0, "duree_mois": 12, "date_debut": D(2026, 1, 1)}])
    e = Engine(t, today=D(2026, 3, 15))
    assert e.total_series(e.accounts_for_view("brut")).iloc[-1] == pytest.approx(1500)
    # 2 mensualités échues au 15/03 -> CRD = 1000
    assert e.accounts["PRET"].value.iloc[-1] == pytest.approx(-1000)
    assert e.total_series(e.accounts_for_view("net")).iloc[-1] == pytest.approx(500)


def test_credit_crd_annuity():
    crd = credit_crd(10000, 0.06, 12, D(2026, 1, 1), pd.Timestamp("2027-01-01"))
    assert crd == pytest.approx(0, abs=1e-6)


def test_xirr_simple():
    r = xirr([(pd.Timestamp("2025-01-01"), -1000), (pd.Timestamp("2026-01-01"), 1100)])
    assert r == pytest.approx(0.10, abs=1e-3)


def test_goal_status_and_needed_payment():
    t = tables(comptes=COMPTES[1:2], soldes=[{"date": D(2026, 1, 1), "id_compte": "LA", "solde": 1000}],
               objectifs=[{"poche": "Sécurité", "nom": "Précaution", "montant_cible": 4000,
                           "date_cible": D(2027, 1, 1), "versement_mensuel": 250, "rendement_vise": 0.0}],
               hypotheses=[{"cle": "depenses_mensuelles", "valeur": 2000}, {"cle": "mois_securite", "valeur": 3}])
    e = Engine(t, today=D(2026, 1, 1))
    g = e.goals()["objectifs"][0]
    assert g["actuel"] == 1000 and g["mois_restants"] == 12
    assert g["versement_necessaire"] == pytest.approx(250)
    assert g["statut"] == "Dans les temps"
    assert g["mois_couverts"] == 0.5


def test_fees_scanner():
    t = tables(comptes=[{"id_compte": "AV", "nom": "AV", "type": "Assurance-vie", "frais_enveloppe": 0.006}],
               supports=[{"isin": "X1", "nom": "Fonds", "classe": "action", "ter": 0.01, "cours_auto": "non"}],
               operations=[{"date": D(2026, 1, 2), "id_compte": "AV", "type": "dépôt", "montant": 10000},
                           {"date": D(2026, 1, 2), "id_compte": "AV", "type": "achat", "isin": "X1", "quantite": 100,
                            "prix_unitaire": 100, "montant": 10000}],
               hypotheses=[{"cle": "rendement_actions", "valeur": 0.05}, {"cle": "frais_etf", "valeur": 0.002}])
    f = Engine(t, today=D(2026, 2, 1)).fees()
    assert f["capital"] == pytest.approx(10000)
    assert f["frais_annuels"] == pytest.approx(100 + 60)      # TER 1 % + enveloppe 0,6 %
    assert f["taux_moyen"] == pytest.approx(1.6)
    fund = next(x for x in f["lignes"] if x["type"] == "support")
    assert fund["niveau"] == "élevé"
    assert fund["economie_possible"] == pytest.approx(10000 * ((1.05 - 0.002) ** 30 - (1.05 - 0.01) ** 30), rel=1e-6)
    assert f["projection"][30]["sans_frais"] > f["projection"][30]["avec_frais"]


def test_diversification_weights():
    t = tables(comptes=COMPTES[:1], supports=[
        {"isin": "A", "nom": "Monde", "classe": "action", "zone": "Monde", "cours_auto": "non"},
        {"isin": "B", "nom": "Émergents", "classe": "action", "zone": "Émergents", "cours_auto": "non"}],
        operations=[{"date": D(2026, 1, 2), "id_compte": "PEA", "type": "achat", "isin": "A", "quantite": 3, "prix_unitaire": 100, "montant": 300},
                    {"date": D(2026, 1, 2), "id_compte": "PEA", "type": "achat", "isin": "B", "quantite": 1, "prix_unitaire": 100, "montant": 100}])
    d = Engine(t, today=D(2026, 1, 31)).diversification()
    assert [z["nom"] for z in d["zones"]] == ["Monde", "Émergents"]
    assert d["zones"][0]["part"] == 75.0
    assert d["plus_grosse_ligne"]["part"] == 75.0
    assert d["lignes_equivalentes"] == pytest.approx(1 / (0.75 ** 2 + 0.25 ** 2), abs=0.05)
    assert d["secteurs"][0]["nom"] == "Non renseigné"


def test_budget_rules_totals_and_subscriptions():
    mv = []
    for m in range(1, 5):
        mv += [{"date": D(2026, m, 1), "id_compte": "C", "libelle": "VIR SALAIRE", "montant": 2000},
               {"date": D(2026, m, 5), "id_compte": "C", "libelle": f"PRLV NETFLIX {m:02d}/2026", "montant": -13.49},
               {"date": D(2026, m, 10), "id_compte": "C", "libelle": "CB SUPERMARCHE", "montant": -[300, 180, 420, 300.0][m - 1]},
               {"date": D(2026, m, 12), "id_compte": "C", "libelle": "VIR VERS PEA", "montant": -500, "categorie": "Épargne"}]
    t = tables(comptes=[{"id_compte": "C", "nom": "Courant", "type": "Compte courant"}], mouvements=mv,
               regles=[{"mot_cle": "salaire", "categorie": "Revenus"}, {"mot_cle": "netflix", "categorie": "Loisirs", "sous_categorie": "Streaming"},
                       {"mot_cle": "supermarche", "categorie": "Alimentation"}])
    b = Engine(t, today=D(2026, 4, 20)).budget()
    assert b["mois"] == "2026-04"
    assert b["revenus"] == 2000 and b["depenses"] == pytest.approx(313.49) and b["epargne"] == 500  # avril : 300 de courses
    assert b["restant"] == pytest.approx(2000 - 313.49)
    assert [c["nom"] for c in b["categories"]] == ["Alimentation", "Loisirs"]
    assert b["abonnements"][0]["montant_mensuel"] == pytest.approx(13.49)
    assert [a["nom"] for a in b["abonnements"]] == ["PRLV NETFLIX 04/2026"]
    assert b["abonnements"][0]["prochain"].startswith("2026-05")
    assert len(b["tendance"]) == 4


def test_simulation_without_volatility_matches_compound_growth():
    t = tables(comptes=COMPTES[1:2], soldes=[{"date": D(2026, 1, 1), "id_compte": "LA", "solde": 10000}],
               hypotheses=[{"cle": "inflation", "valeur": 0.0}, {"cle": "depenses_mensuelles", "valeur": 1000},
                           {"cle": "taux_retrait", "valeur": 0.04}])
    sim = Engine(t, today=D(2026, 1, 1)).simulation(versement=0, rendement=0.05, volatilite=0.0, annees=10, scenarios=50)
    assert sim["serie"][10]["p50"] == pytest.approx(10000 * 1.05 ** 10, rel=1e-6)
    assert sim["cible"] == pytest.approx(300000)
    assert sim["proba"][-1]["proba"] == 0


def test_dividends_projection_uses_current_quantity():
    t = tables(comptes=[{"id_compte": "CTO", "nom": "CTO", "type": "CTO"}], supports=SUPPORTS, operations=[
        {"date": D(2025, 3, 3), "id_compte": "CTO", "type": "dépôt", "montant": 2000},
        {"date": D(2025, 3, 3), "id_compte": "CTO", "type": "achat", "isin": "X1", "quantite": 10, "prix_unitaire": 50, "montant": 500},
        {"date": D(2025, 6, 16), "id_compte": "CTO", "type": "dividende", "isin": "X1", "montant": 20},
        {"date": D(2025, 9, 1), "id_compte": "CTO", "type": "achat", "isin": "X1", "quantite": 10, "prix_unitaire": 50, "montant": 500},
    ])
    d = Engine(t, today=D(2026, 1, 15)).dividends()
    assert d["recu_12m"] == pytest.approx(20)
    # 2 € par part, 20 parts détenues aujourd'hui, versé de nouveau en juin 2026
    assert d["a_venir_12m"] == pytest.approx(40)
    assert d["prochains"][0]["date"] == "2026-06-16"
    assert d["titres"][0]["rendement"] == pytest.approx(40 / 1000 * 100)


def test_taxes_by_envelope():
    t = tables(comptes=[
        {"id_compte": "PEA", "nom": "PEA", "type": "PEA", "date_ouverture": D(2019, 1, 1)},
        {"id_compte": "CTO", "nom": "CTO", "type": "CTO"},
        {"id_compte": "LA", "nom": "Livret A", "type": "Livret A"},
    ], supports=SUPPORTS, operations=[
        {"date": D(2026, 1, 2), "id_compte": "PEA", "type": "dépôt", "montant": 1000},
        {"date": D(2026, 1, 2), "id_compte": "PEA", "type": "achat", "isin": "X1", "quantite": 10, "prix_unitaire": 100, "montant": 1000},
        {"date": D(2026, 1, 2), "id_compte": "CTO", "type": "dépôt", "montant": 1000},
        {"date": D(2026, 1, 2), "id_compte": "CTO", "type": "achat", "isin": "X1", "quantite": 10, "prix_unitaire": 100, "montant": 1000},
    ], soldes=[{"date": D(2026, 1, 2), "id_compte": "LA", "solde": 500}])
    prices = pd.DataFrame({"ticker": ["X1.PA"] * 2, "date": pd.to_datetime(["2026-01-02", "2026-02-02"]), "close_eur": [100.0, 150.0]})
    rows = {r["id"]: r for r in Engine(t, prices, today=D(2026, 2, 10)).taxes()["comptes"]}
    assert rows["PEA"]["plus_value"] == pytest.approx(500)
    assert rows["PEA"]["impot"] == pytest.approx(500 * 0.186)   # ouvert depuis plus de 5 ans
    assert rows["CTO"]["impot"] == pytest.approx(500 * 0.314)
    assert rows["LA"]["impot"] == 0


def test_rebalance_fills_gaps_without_selling():
    t = tables(comptes=COMPTES[:2], supports=SUPPORTS, operations=[
        {"date": D(2026, 1, 2), "id_compte": "PEA", "type": "achat", "isin": "X1", "quantite": 60, "prix_unitaire": 100, "montant": 6000},
    ], soldes=[{"date": D(2026, 1, 2), "id_compte": "LA", "solde": 4000}],
        allocation_cible=[{"classe": "Actions", "part_cible": 0.7}, {"classe": "livrets", "part_cible": 0.3}])
    r = Engine(t, today=D(2026, 1, 10)).rebalance(1000)
    lines = {x["classe"]: x for x in r["lignes"]}
    # après versement : 11 000 €, cible actions 7 700 € → il manque 1 700 €, tout le versement y va
    assert lines["Actions"]["a_placer"] == pytest.approx(1000)
    assert lines["Livrets"]["a_placer"] == pytest.approx(0)
    assert lines["Actions"]["ecart"] == pytest.approx(-10)


def test_security_history_and_running_pru():
    t = tables(comptes=COMPTES[:1], supports=SUPPORTS, operations=[
        {"date": D(2026, 1, 2), "id_compte": "PEA", "type": "achat", "isin": "X1", "quantite": 10, "prix_unitaire": 100, "montant": 1000},
        {"date": D(2026, 2, 2), "id_compte": "PEA", "type": "achat", "isin": "X1", "quantite": 10, "prix_unitaire": 120, "montant": 1200},
        {"date": D(2026, 3, 2), "id_compte": "PEA", "type": "vente", "isin": "X1", "quantite": 5, "prix_unitaire": 130, "montant": 650},
    ])
    r = Engine(t, today=D(2026, 3, 31)).security("X1", "TOUT")
    assert r["quantite"] == pytest.approx(15)
    assert r["pru"] == pytest.approx(110)
    assert [o["type"] for o in r["operations"]] == ["vente", "achat", "achat"]
    pts = {p["d"]: p["pru"] for p in r["serie"]}
    assert pts["2026-01-02"] == pytest.approx(100)
    assert pts["2026-02-02"] == pytest.approx(110)      # (1000 + 1200) / 20
    assert pts["2026-03-02"] == pytest.approx(110)      # une vente ne change pas le PRU
    assert Engine(t, today=D(2026, 3, 31)).security("INCONNU", "TOUT") is None
