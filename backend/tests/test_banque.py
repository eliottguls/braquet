import datetime as dt

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app import banque
from app.importer import Report
from app.releves import merge_into
from test_engine import tables

APP_ID = "00000000-1111-4222-8333-444444444444"


@pytest.fixture()
def key_file(tmp_path):
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    p = tmp_path / f"{APP_ID}.pem"
    p.write_bytes(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                  serialization.NoEncryption()))
    return p, k.public_key()


def test_jwt_and_key_lookup(key_file, tmp_path):
    p, pub = key_file
    assert banque.key_path(tmp_path, APP_ID) == p
    token = banque.make_jwt(APP_ID, p.read_bytes(), now=1_700_000_000)
    assert jwt.get_unverified_header(token)["kid"] == APP_ID
    claims = jwt.decode(token, pub, algorithms=["RS256"], audience="api.enablebanking.com",
                        options={"verify_exp": False})
    assert claims["iss"] == "enablebanking.com" and claims["exp"] - claims["iat"] == 3600


def test_state_only_returns_to_braquet():
    token, state = banque.encode_state("https://braquet.tail1234.ts.net")
    assert banque.decode_state(state) == (token, "https://braquet.tail1234.ts.net")
    assert banque.decode_state(banque.encode_state("http://127.0.0.1:8765")[1])[1] == "http://127.0.0.1:8765"
    with pytest.raises(banque.BanqueError):
        banque.encode_state("https://pirate.example.com")


def test_transaction_rows():
    debit = {"transaction_amount": {"amount": "62.35", "currency": "EUR"}, "credit_debit_indicator": "DBIT",
             "status": "BOOK", "booking_date": "2026-12-03", "remittance_information": ["CARTE 02/12", "SUPERMARCHE"],
             "entry_reference": "T1"}
    credit = {"transaction_amount": {"amount": "2450.00", "currency": "EUR"}, "credit_debit_indicator": "CRDT",
              "status": "BOOK", "value_date": "2026-11-27", "debtor": {"name": "EMPLOYEUR"}, "entry_reference": "E9"}
    pending = {**debit, "status": "PDNG", "transaction_id": "T2"}
    assert banque.tx_row(debit) == {"id": "T1", "date": "2026-12-03", "libelle": "CARTE 02/12 SUPERMARCHE", "montant": -62.35}
    assert banque.tx_row(credit) == {"id": "E9", "date": "2026-11-27", "libelle": "EMPLOYEUR", "montant": 2450.0}
    assert banque.tx_row(pending) is None
    assert banque.pick_balance([{"balance_type": "ITAV", "balance_amount": {"amount": "10"}},
                                {"balance_type": "CLBD", "balance_amount": {"amount": "1234.5"}, "reference_date": "2026-12-20"}]) \
        == ("2026-12-20", 1234.5)


class FakeClient:
    """Répond comme Enable Banking : deux pages d'opérations puis un solde."""
    def __init__(self):
        self.calls = []

    def request(self, method, path, **kw):
        self.calls.append((method, path, kw.get("params")))
        if path.endswith("/transactions"):
            if not (kw.get("params") or {}).get("continuation_key"):
                return {"transactions": [{"transaction_amount": {"amount": "4.20"}, "credit_debit_indicator": "DBIT",
                                          "status": "BOOK", "booking_date": "2026-12-03",
                                          "remittance_information": ["BOULANGERIE"], "transaction_id": "A"}],
                        "continuation_key": "page2"}
            return {"transactions": [{"transaction_amount": {"amount": "12.90"}, "credit_debit_indicator": "DBIT",
                                      "status": "BOOK", "booking_date": "2026-12-05",
                                      "remittance_information": ["ASSURANCE"], "transaction_id": "B"}],
                    "continuation_key": None}
        if path.endswith("/balances"):
            return {"balances": [{"balance_type": "CLBD", "balance_amount": {"amount": "980.10"}, "reference_date": "2026-12-05"}]}
        raise AssertionError(path)


def test_sync_writes_statements_then_import_dedupes(tmp_path):
    cfg = {"sessions": [{"session_id": "S", "statut": "active", "comptes": [
        {"uid": "aaaaaaaa-1111-2222-3333-444444444444", "nom": "Compte", "id_compte": "COURANT", "dernier_synchro": None},
        {"uid": "bbbbbbbb-1111-2222-3333-444444444444", "nom": "Livret", "id_compte": None}]}]}
    fc = FakeClient()
    res = banque.sync(fc, cfg, tmp_path)
    assert res["comptes"] == 1 and res["mouvements"] == 2 and res["soldes"] == 1
    assert fc.calls[0][2] == {"strategy": "longest"} and fc.calls[1][2]["continuation_key"] == "page2"
    assert cfg["sessions"][0]["comptes"][0]["dernier_synchro"]
    # deuxième synchro : depuis la dernière date, sans doublon
    res2 = banque.sync(FakeClient(), cfg, tmp_path)
    assert res2["mouvements"] == 0
    t = tables(comptes=[{"id_compte": "COURANT", "nom": "Compte courant", "type": "Compte courant"}])
    merge_into(t, tmp_path, Report())
    assert sorted(t["mouvements"]["montant"]) == [-12.9, -4.2]
    assert list(t["soldes"]["solde"]) == [980.1]
    assert t["soldes"]["date"].iloc[0] == dt.date(2026, 12, 5)


def test_owner_survives_a_generic_account_name():
    s = lambda *n: [{"comptes": [{"nom": x}]} for x in n]  # noqa: E731
    me = {"dupont", "guillaume"}
    assert banque.owner(s("M DUPONT GUILLAUME", "Guillaume Dupont", "Compte EUR", "Revolut")) == me
    assert banque.owner(s("M DUPONT GUILLAUME", "MARTIN LEA")) == frozenset() == banque.owner(s("Compte courant"))


def test_new_link_replaces_the_empty_one():
    class C:
        def request(self, *a, **k):
            return {"session_id": "S2", "accounts": [{"uid": "u", "name": "Guillaume Dupont"}]}
    token, state = banque.encode_state("http://127.0.0.1:8765")
    cfg = {"en_attente": {token: {"banque": "Revolut", "pays": "FR"}},
           "sessions": [{"session_id": "S1", "banque": "Revolut", "comptes": []}, {"session_id": "S0", "banque": "Autre", "comptes": [{"uid": "x"}]}]}
    banque.finish_auth(C(), cfg, "code", state)
    assert [x["session_id"] for x in cfg["sessions"]] == ["S0", "S2"]


def test_accounts_linked_later_are_picked_up():
    class C:
        def request(self, method, path, **k):
            if path == "/sessions/S1":
                return {"status": "AUTHORIZED", "accounts": ["u1"]}
            if path == "/accounts/u1/details":
                return {"name": "Guillaume Dupont", "currency": "EUR", "cash_account_type": "CACC", "account_id": {"iban": "FR761234"}}
            raise banque.BanqueError("Enable Banking a répondu 404 : expired")
    cfg = {"sessions": [{"session_id": "S1", "banque": "Revolut", "statut": "active", "comptes": []},
                        {"session_id": "S2", "banque": "Autre", "statut": "active", "comptes": []}]}
    assert banque.refresh_empty(C(), cfg) == 1
    assert cfg["sessions"][0]["comptes"][0]["iban"] == "•••• 1234" and cfg["sessions"][1]["comptes"] == []
    assert "404" in cfg["sessions"][1]["statut_banque"]
