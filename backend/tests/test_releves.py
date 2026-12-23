import datetime as dt

import pytest

from app.importer import Report
from app.releves import merge_into, parse_amount, parse_csv
from test_engine import tables

D = dt.date

# export type BoursoBank : montant signé, séparateur ;, UTF-8
BOURSO = """dateOp;dateVal;label;category;categoryParent;amount;accountNum
2026-11-27;2026-11-27;"VIR SALAIRE NOVEMBRE";"Salaire";"Revenus";2 450,00;XXXX
2026-11-28;2026-11-28;"CARTE 27/11 SUPERMARCHE";"Alimentation";"Vie quotidienne";-62,35;XXXX
2026-11-28;2026-11-28;"CARTE 27/11 SUPERMARCHE";"Alimentation";"Vie quotidienne";-62,35;XXXX
""".encode("utf-8")

# export type banque de réseau : lignes d'en-tête avant le tableau, débit / crédit séparés, Windows-1252
RESEAU = """Compte courant
Solde au 30/11/2026;1 234,56
Date;Libellé;Débit euros;Crédit euros
28/11/2026;CARTE 27/11 SUPERMARCHE;62,35;
30/11/2026;PRLV ÉNERGIE;45,00;
""".encode("cp1252")

COURTIER = """Date d'exécution;Opération;Valeur;Code ISIN;Quantité;Cours;Frais;Montant net
05/02/2026;Achat comptant;AMUNDI MSCI WORLD;LU1681043599;2;550,00;1,99;-1101,99
15/04/2026;Coupon;ACTION RENDEMENT;FR0000000001;;;;22,00
10/05/2026;Versement;;;;;;400,00
""".encode("utf-8")


def test_parse_amounts():
    assert parse_amount("1 234,56") == pytest.approx(1234.56)
    assert parse_amount("-1.234,56 €") == pytest.approx(-1234.56)
    assert parse_amount("1,234.56") == pytest.approx(1234.56)
    assert parse_amount("") is None


def test_parse_bank_exports():
    a = parse_csv(BOURSO)
    assert a["genre"] == "mouvements" and len(a["lignes"]) == 3
    assert a["lignes"][0]["montant"] == pytest.approx(2450)
    b = parse_csv(RESEAU)
    assert b["genre"] == "mouvements"
    assert [x["montant"] for x in b["lignes"]] == [-62.35, -45.0]
    assert b["lignes"][1]["libelle"] == "PRLV ÉNERGIE"


def test_parse_broker_export():
    r = parse_csv(COURTIER)
    assert r["genre"] == "operations"
    achat, coupon, versement = r["lignes"]
    assert (achat["type"], achat["isin"], achat["quantite"], achat["montant"], achat["frais"]) == ("achat", "LU1681043599", 2, 1100.0, 1.99)
    assert (coupon["type"], coupon["isin"], coupon["montant"]) == ("dividende", "FR0000000001", 22.0)
    assert (versement["type"], versement["montant"]) == ("dépôt", 400.0)


def test_merge_without_duplicates(tmp_path):
    (tmp_path / "COURANT").mkdir()
    (tmp_path / "COURANT" / "bourso.csv").write_bytes(BOURSO)
    (tmp_path / "COURANT" / "reseau.csv").write_bytes(RESEAU)   # recouvre la ligne du 28/11
    (tmp_path / "PEA").mkdir()
    (tmp_path / "PEA" / "historique.csv").write_bytes(COURTIER)
    t = tables(comptes=[{"id_compte": "COURANT", "nom": "Compte courant", "type": "Compte courant"},
                        {"id_compte": "PEA", "nom": "PEA", "type": "PEA"}],
               mouvements=[{"date": D(2026, 11, 27), "id_compte": "COURANT", "libelle": "VIR SALAIRE NOVEMBRE", "montant": 2450}])
    rep = Report()
    res = merge_into(t, tmp_path, rep)
    mv = t["mouvements"]
    # salaire déjà dans Excel ; 2 courses identiques le 28/11 (max des deux fichiers) ; énergie
    assert res["mouvements"] == 3
    assert len(mv) == 4
    assert sorted(mv["montant"]) == [-62.35, -62.35, -45.0, 2450]
    assert res["operations"] == 3
    assert set(t["supports"]["isin"]) == {"LU1681043599", "FR0000000001"}
    # un second import ne rajoute rien
    rep2 = Report()
    assert merge_into(t, tmp_path, rep2)["mouvements"] == 0
