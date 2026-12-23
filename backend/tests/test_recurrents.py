import pandas as pd

from app import recurrents as r

ME = {"guillaume", "dupont"}
T = pd.Timestamp("2026-12-23")


def frame(rows):
    df = pd.DataFrame(rows, columns=["date", "libelle", "montant", "categorie", "nature"])
    df["date"] = pd.to_datetime(df["date"])
    return df


def test_own_transfers():
    f = lambda s: r.own_transfer(s, ME)  # noqa: E731
    assert f("VIR INST vers BOURSORAMA de DUPONT GUILLAUME - Transfert PEA 26001") == "Épargne"
    assert f("VIR INST vers REVOLUT PERSO de DUPONT GUILLAUME 26001") == "Virement interne"
    assert f("VIR INST vers LUCAS MARTIN de DUPONT GUILLAUME 26002") is None
    assert f("VIR SEPA DUPONT GUILLAUME de DUPONT GUILLAUME - Transfert PEA Réf 2") == "Épargne"
    assert f("VIR CAF DES DE L'AIN DUPONT GUILLAUME") is None
    assert f("CARTE 04/12 REVOLUT") is None
    assert f("vers REVOLUT PERSO de DUPONT GUILLAUME 2600000000000001") == "Virement interne"
    assert f("vers LEA MARTIN de DUPONT GUILLAUME 26001") is None


def test_missed_payment_moves_to_next_cycle():
    rows = [(f"2026-{m:02d}-04", "VIR CAF D'ICI" if m % 2 else "VIR CAF D.ICI", 78.0, "Revenus", "revenu") for m in range(7, 12)]
    s = r.detect(frame(rows), T)
    assert len(s) == 1 and s[0]["retard"] and s[0]["prochain"] == pd.Timestamp("2027-01-04")


def test_monthly_and_yearly_detection_with_changing_codes():
    rows = [(f"2026-{m:02d}-05", f"CARTE 04/{m:02d} Spotify P{m}A1B Stockholm", -(8.99 if m < 12 else 9.99), "Charges", "depense") for m in range(8, 13)]
    rows += [("2025-12-28", "PRLV ASSURANCE 88", -120.0, "Voiture", "depense"), ("2024-12-28", "PRLV ASSURANCE 77", -118.0, "Voiture", "depense")]
    rows += [(f"2026-{m:02d}-10", "PRLV SALLE SPORT", -30.0, "Loisirs", "depense") for m in range(1, 6)]      # arrêté
    rows += [("2026-10-02", "CARTE LIDL", -20.0, "Charges", "depense"), ("2026-10-09", "CARTE LIDL", -45.0, "Charges", "depense")]
    s = {x["cle"]: x for x in r.detect(frame(rows), T)}
    assert set(s) == {"spotify", "assurance"}
    sp, a = s["spotify"], s["assurance"]
    assert sp["prochain"] == pd.Timestamp("2027-01-05") and sp["hausse"] == 1.0
    assert a["frequence"] == "annuel" and a["par_mois"] == 10 and a["prochain"] == pd.Timestamp("2026-12-28")
    ev = r.month_events(list(s.values()), "2026-12", T)
    assert [(e["date"].day, e["prevu"]) for e in ev] == [(5, False), (28, True)]
    assert len(r.month_events(list(s.values()), "2027-02", T)) == 1


def test_ignored_and_end_of_month():
    rows = [(d, "PRLV LOYER", -550.0, "Maison", "depense") for d in ("2026-08-31", "2026-09-30", "2026-10-31", "2026-11-30")]
    s = r.detect(frame(rows), T)
    assert s[0]["prochain"].strftime("%m-%d") in ("12-30", "12-31")
    assert r.detect(frame(rows), T, {"loyer"}) == []


def test_drifting_dates_and_cities_are_one_subscription():
    ds = ["2026-01-27", "2026-02-27", "2026-03-27", "2026-05-11", "2026-06-10", "2026-07-10", "2026-08-10", "2026-09-22", "2026-10-22", "2026-12-05"]
    rows = [(d, f"CARTE 01/01 Spotify {c}", -9.99, "Charges", "depense") for d, c in zip(ds, ["P3 Stockholm", "France PARIS", "P4 Regeringsgatan"] * 4)]
    s = r.detect(frame(rows), T)
    assert len(s) == 1 and s[0]["nom"] == "Spotify" and s[0]["prochain"] == pd.Timestamp("2027-01-05")


def test_readable_names():
    assert r.nice("VIR COMPAGNIE X SALAIRES 07/26 262") == "Salaire"
    assert r.nice("vers REVOLUT PERSO de DUPONT GUILLAUME 2600") == "Virement vers Revolut Perso"
    assert r.nice("VIR SEPA DUPONT GUILLAUME de DUPONT GUILLAUME - Transfert") == "Virement entre tes comptes"
    assert r.nice("CARTE 18/12 BURGER KING LA VILLE") == "Burger King la Ville"


def test_transfer_between_own_accounts_is_counted_once(monkeypatch):
    from app.engine import Engine
    rows = []
    for m in ("2026-09", "2026-10", "2026-11"):
        rows += [{"date": f"{m}-01", "id_compte": "A", "libelle": "vers BOURSORAMA de DUPONT GUILLAUME - Transfert PEA", "montant": -100.0},
                 {"date": f"{m}-03", "id_compte": "B", "libelle": "VIR SEPA DUPONT GUILLAUME de DUPONT GUILLAUME - Transfert PEA", "montant": 100.0}]
    e = Engine.__new__(Engine)
    e.t, e.today, e.owner = {"mouvements": pd.DataFrame(rows)}, pd.Timestamp("2026-11-15"), frozenset({"dupont", "guillaume"})
    b = e.budget("2026-11")
    assert b["epargne"] == 100 and b["revenus"] == 0 and b["depenses"] == 0 and b["restant"] == -100
    assert [(r["sens"], r["montant"]) for r in e.recurring()] == [("sortie", 100)]


def test_transfer_sent_from_the_bank_app_to_own_account():
    me = {"dupont", "guillaume"}
    assert r.own_transfer("VIR Virement depuis BoursoBank DUPONT GUILLAUME Réf : SCT12", me) == "Virement interne"
    assert r.own_transfer("VIR Virement depuis BoursoBank MARTIN LEA Réf : SCT12", me) is None
    assert r.own_transfer("VIR Virement depuis BoursoBank DUPONT JEROME Réf : SCT12", me) is None
