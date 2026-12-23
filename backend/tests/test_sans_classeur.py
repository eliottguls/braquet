import datetime as dt

import pytest

from app import banque, positions
from app.engine import Engine
from app.importer import read_workbook
from test_banque import FakeClient

BOURSO = ('"name";"isin";"quantity";"buyingPrice";"lastPrice";"intradayVariation";"amount"\n'
          '"AMUNDI MSCI WORLD";"LU1681043599";"10";"400,00";"500,00";"0,1";"5 000,00"\n'
          '"AIR LIQUIDE";"FR0000120073";"5";"150,00";"160,00";"0,1";"800,00"\n')


def session(**kw):
    return {"sessions": [{"session_id": "S", "statut": "active", "banque": "Boursorama Banque", "comptes": [
        {"uid": "aaaaaaaa-1111", "nom": "M DUPONT", "type": "CACC", "iban": "•••• 1234", "id_compte": None, **kw}]}]}


def test_bank_account_created_without_workbook(tmp_path):
    cfg = session()
    assert banque.ensure_accounts(cfg, tmp_path, set()) == 1
    assert banque.ensure_accounts(cfg, tmp_path, set()) == 0
    banque.sync(FakeClient(), cfg, tmp_path)
    t, rep, _ = read_workbook(None, "x", tmp_path)
    assert rep.errors == []
    e = Engine(t)
    a = e.accounts["COMPTE_COURANT_BOURSORAMA_BANQUE"]
    assert a.type == "Compte courant" and a.value.iloc[-1] == 980.1
    assert len(t["mouvements"]) == 2


def test_ignored_account_is_not_created_and_files_can_come_back(tmp_path):
    assert banque.ensure_accounts(session(ignore=True), tmp_path, set()) == 0
    cfg = session()
    banque.ensure_accounts(cfg, tmp_path, set())
    banque.sync(FakeClient(), cfg, tmp_path)
    cid = cfg["sessions"][0]["comptes"][0]["id_compte"]
    banque.move_files(tmp_path, "aaaaaaaa-1111", cid, None)
    t, rep, _ = read_workbook(None, "x", tmp_path)
    assert len(t["comptes"]) == 0 and rep.errors == [] and rep.warnings == []
    banque.move_files(tmp_path, "aaaaaaaa-1111", None, "AUTRE")
    assert len(list((tmp_path / "AUTRE").glob("*.csv"))) == 2


def test_twin_transactions_are_kept():
    rows = banque.number_twins([{"id": "habc"}, {"id": "habc"}, {"id": "R1"}])
    assert [r["id"] for r in rows] == ["habc", "habc-2", "R1"]


def test_positions_snapshots(tmp_path):
    from app.releves import write_account
    rows, warns = positions.parse(BOURSO)
    assert warns == [] and rows[0]["quantite"] == 10 and rows[0]["pru"] == 400
    d = tmp_path / "PEA_X"
    write_account(d, {"nom": "PEA X", "type": "PEA"})
    today = dt.date.today()
    positions.save(d, today - dt.timedelta(days=5), rows)
    t, rep, _ = read_workbook(None, "x", tmp_path)
    assert rep.errors == []
    a = Engine(t).accounts["PEA_X"]
    assert a.value.iloc[-1] == pytest.approx(5800)
    assert sum(p["cost"] for p in a.positions.values()) == pytest.approx(4750)
    # achat de 10 parts à 500 (PRU 450), vente de toute la ligne Air Liquide
    rows2 = [{**rows[0], "quantite": 20.0, "pru": 450.0}]
    positions.save(d, today, rows2)
    t, rep, _ = read_workbook(None, "x", tmp_path)
    assert rep.errors == []
    ops = t["operations"].to_dict("records")[-2:]
    assert {(o["type"], o["quantite"], o["montant"]) for o in ops} == {("achat", 10.0, 5000.0), ("vente", 5.0, 800.0)}
    a = Engine(t).accounts["PEA_X"]
    assert a.positions["LU1681043599"]["cost"] == pytest.approx(9000)


def test_pasted_table_french_headers_and_missing_isin():
    txt = "Valeur\tCode ISIN\tQuantité\tPRU\tCours\nTOTAL\tFR0000120271\t3\t50,5 €\t55,1 €\nMystère\t\t2\t10\t11\n"
    rows, warns = positions.parse(txt)
    assert [(r["isin"], r["quantite"], r["pru"], r["cours"]) for r in rows] == [("FR0000120271", 3, 50.5, 55.1)]
    assert "Mystère" in warns[0]


def test_history_wins_over_positions_but_keeps_tickers(tmp_path):
    from app.releves import write_account
    d = tmp_path / "PEA_X"
    write_account(d, {"nom": "PEA X", "type": "PEA"})
    (d / "historique.csv").write_text("date;operation;nom;isin;quantite;cours;frais;montant\n"
        "2026-01-02;versement;;;;;;1000\n2026-01-02;achat;MSCI;LU1681043599;2;400;0;800\n", encoding="utf-8")
    rows, _ = positions.parse(BOURSO)
    rows[0]["ticker"] = "CW8.PA"
    positions.save(d, dt.date.today(), rows[:1])
    t, rep, _ = read_workbook(None, "x", tmp_path)
    assert rep.errors == [] and len(t["operations"]) == 2
    s = t["supports"].iloc[0]
    assert s["ticker"] == "CW8.PA" and s["cours_auto"] == "oui"
    a = Engine(t).accounts["PEA_X"]
    assert a.value.iloc[-1] == pytest.approx(200 + 2 * 500)


def test_gain_since_origin_matches_cost_basis(tmp_path):
    from app.releves import write_account
    d = tmp_path / "PEA_X"
    write_account(d, {"nom": "PEA X", "type": "PEA"})
    day = dt.date.today() - dt.timedelta(days=30)
    (d / "h.csv").write_text("date;operation;nom;isin;quantite;cours;frais;montant\n"
        f"{day};versement;;;;;;1000\n{day};achat;MSCI;LU1681043599;2;400;0;800\n", encoding="utf-8")
    r = {"isin": "LU1681043599", "nom": "MSCI", "quantite": 2, "pru": 400, "cours": 500, "ticker": ""}
    positions.save(d, day, [r])
    t, _, _ = read_workbook(None, "x", tmp_path)
    e = Engine(t)
    a = e.accounts["PEA_X"]
    assert e.account_row(a, e.period_start("TOUT"))["plus_value"] == 200     # 1 200 € - 1 000 € versés
    assert e.account_row(a, e.period_start("7J"))["plus_value"] == 0


def test_account_taken_over_midway(tmp_path):
    from app.releves import write_account
    d = tmp_path / "PEA_X"
    write_account(d, {"nom": "PEA X", "type": "PEA", "reprise_au": "2026-01-02", "gains_anterieurs": 50, "frais_anterieurs": 5})
    (d / "h.csv").write_text("date;operation;nom;isin;quantite;cours;frais;montant\n"
        "2026-01-02;versement;;;;;;1000\n2026-01-02;achat;MSCI;LU1681043599;2;400;0;800\n", encoding="utf-8")
    (tmp_path / "supports.json").write_text('{"LU1681043599": {"ter": 0.0038, "zone": "Monde"}}')
    t, rep, _ = read_workbook(None, "x", tmp_path)
    e = Engine(t)
    assert rep.errors == [] and t["supports"].iloc[0]["ter"] == 0.0038
    p = e.analysis("TOUT")
    assert p["portefeuille"]["plus_values_realisees"] == 50 and p["portefeuille"]["frais"] == 5
    row = e.taxes()["comptes"][0]
    assert row["plus_value"] == 50 and row["note"] == "Date d'ouverture inconnue"
