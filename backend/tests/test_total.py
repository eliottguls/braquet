import datetime as dt

from app.engine import Engine
from tests.test_engine import tables

D = dt.date


def test_accounts_total_is_the_net_worth_of_the_home_page():
    e = Engine(tables(comptes=[{"id_compte": "A", "nom": "Courant", "type": "Compte courant"}, {"id_compte": "L", "nom": "Livret", "type": "Livret A"}],
                      soldes=[{"date": D(2026, 1, 1), "id_compte": "A", "solde": 100.0}, {"date": D(2026, 1, 1), "id_compte": "L", "solde": 250.5}]), {}, today=D(2026, 2, 1))
    assert e.accounts_list("TOUT")["total"] == e.summary("net", "TOUT")["total"] == 350.5
