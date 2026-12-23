import datetime as dt

import pytest

from app.engine import Engine
from test_engine import tables

D = dt.date
T = D(2026, 12, 23)


def base(**kw):
    return tables(comptes=[{"id_compte": "C", "nom": "Courant", "type": "Compte courant"},
                           {"id_compte": "P", "nom": "PEA", "type": "PEA", **kw}],
                  soldes=[{"date": T, "id_compte": "C", "solde": 1000.0}],
                  mouvements=[{"date": D(2026, 10, 1), "id_compte": "C", "libelle": "SALAIRE", "montant": 2000.0},
                              {"date": D(2026, 11, 10), "id_compte": "C", "libelle": "VIR PEA", "montant": -500.0},
                              {"date": D(2026, 12, 20), "id_compte": "C", "libelle": "COURSES", "montant": -100.0}],
                  operations=[{"date": D(2026, 11, 10), "id_compte": "P", "type": "dépôt", "montant": 500.0}])


def test_past_balance_rebuilt_from_operations():
    e = Engine(base(), today=T)
    v = e.accounts["C"].value
    assert v["2026-10-01"] == 1600 and v["2026-11-09"] == 1600 and v["2026-11-10"] == 1100 and v["2026-12-23"] == 1000
    net = e.total_series(list(e.accounts.values()))
    assert net["2026-11-09"] == net["2026-11-10"] == 1600      # un virement entre ses comptes ne change pas le total
    o = e.summary("net", "1M")
    assert o["variation"]["variation"] == -100 and o["origine"]["epargne"] == -100 and o["origine"]["bourse"] == 0


def test_curve_starts_when_every_account_is_known():
    e = Engine(base(reprise_au=D(2026, 11, 10)), today=T)
    assert e.start.date() == D(2026, 11, 10) and e.accounts["C"].value.iloc[0] == 1100


def test_two_balances_not_explained_are_not_bridged():
    t = base()
    t["soldes"] = tables(soldes=[{"date": D(2026, 12, 1), "id_compte": "C", "solde": 5000.0}, {"date": T, "id_compte": "C", "solde": 1000.0}])["soldes"]
    v = Engine(t, today=T).accounts["C"].value
    assert v["2026-12-22"] == 5000 and v["2026-11-20"] == pytest.approx(5000)


def test_account_without_history_is_flat():
    t = tables(comptes=[{"id_compte": "C", "nom": "Courant", "type": "Compte courant"}, {"id_compte": "L", "nom": "Livret", "type": "Livret A", "solde_constant": 1}],
               soldes=[{"date": T, "id_compte": "C", "solde": 10.0}, {"date": T, "id_compte": "L", "solde": 700.0}],
               mouvements=[{"date": D(2026, 12, 1), "id_compte": "C", "libelle": "X", "montant": 5.0}])
    e = Engine(t, today=T)
    assert e.accounts["L"].value["2026-12-01"] == 700 and e.summary("net", "TOUT")["historique_estime"] == ["Livret"]


def test_todays_balance_is_always_the_banks():
    t = base()
    t["soldes"] = tables(soldes=[{"date": D(2026, 12, 1), "id_compte": "C", "solde": 800.0}])["soldes"]
    v = Engine(t, today=T).accounts["C"].value
    assert v.iloc[-1] == 800 and v["2026-11-09"] == 1300
