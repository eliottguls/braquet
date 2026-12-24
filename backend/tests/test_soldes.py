import datetime as dt

import pytest
from fastapi import HTTPException

from app import main, soldes
from app.engine import Engine
from app.importer import read_workbook
from app.releves import write_account


@pytest.fixture
def livret(tmp_path, monkeypatch):
    """Un livret avec deux soldes ; la relecture passe par le vrai import."""
    d = tmp_path / "releves" / "LIVRET_A_X"
    write_account(d, {"nom": "Livret A X", "type": "Livret A", "solde_constant": 1})
    (d / soldes.FICHIER).write_text("date;solde\n2026-01-05;100.00\n2026-02-05;150.00\n", encoding="utf-8")
    monkeypatch.setattr(main.db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(main, "_reimport", lambda: {"ok": not read_workbook(None, "x", main.app_dir())[1].errors})
    return d


def valeur(d):
    return Engine(read_workbook(None, "x", d.parent)[0]).accounts[d.name].value.iloc[-1]


def body(date, solde, ancienne=None):
    return main.SaisieBody(date=date, solde=solde, ancienne=ancienne)


def test_list_shows_latest_first(livret):
    c = main.soldes_list()["comptes"][0]
    assert c["nom"] == "Livret A X" and [s["solde"] for s in c["saisies"]] == [150, 100]


def test_correct_amount_and_date(livret):
    main.solde_edit(livret.name, body("2026-02-06", 175.5, "2026-02-05"))
    assert soldes.lire(livret) == {"2026-01-05": 100, "2026-02-06": 175.5} and valeur(livret) == 175.5


def test_add_and_never_overwrite_silently(livret):
    main.solde_edit(livret.name, body("2026-03-01", 200))
    assert valeur(livret) == 200
    for b in (body("2026-01-05", 1), body("2026-01-05", 1, "2026-03-01")):
        with pytest.raises(HTTPException) as e:
            main.solde_edit(livret.name, b)
        assert e.value.status_code == 409
    with pytest.raises(HTTPException):
        main.solde_edit(livret.name, body(dt.date.today() + dt.timedelta(days=1), 1))
    assert len(soldes.lire(livret)) == 3


def test_delete_one_then_the_account_and_keep_a_copy(livret):
    assert main.solde_delete(livret.name, dt.date(2026, 2, 5))["compte_supprime"] is False
    assert valeur(livret) == 100
    assert main.solde_delete(livret.name, dt.date(2026, 1, 5))["compte_supprime"] is True
    assert not livret.exists()
    copies = sorted((livret.parent.parent / "corbeille").iterdir())
    assert len(copies) == 2 and soldes.lire(copies[0]) == {"2026-01-05": 100, "2026-02-05": 150}


def test_account_with_other_statements_is_kept(livret):
    (livret / "autre.csv").write_text("x", encoding="utf-8")
    soldes.supprimer(livret, livret.parent.parent / "corbeille", "2026-01-05")
    assert soldes.supprimer(livret, livret.parent.parent / "corbeille", "2026-02-05")[1] is False
    assert (livret / "autre.csv").exists()


def test_failed_reload_restores_everything(livret, monkeypatch):
    monkeypatch.setattr(main, "_reimport", lambda: {"ok": False})
    avant = soldes.lire(livret)
    with pytest.raises(HTTPException):
        main.solde_edit(livret.name, body("2026-03-01", 200))
    with pytest.raises(HTTPException):
        main.solde_delete(livret.name, dt.date(2026, 2, 5))
    assert soldes.lire(livret) == avant


def test_unknown_account_or_path_is_refused(livret):
    for cid in ("AUTRE", "..", "../releves/LIVRET_A_X"):
        with pytest.raises(HTTPException) as e:
            main.solde_delete(cid, dt.date(2026, 1, 5))
        assert e.value.status_code == 404
