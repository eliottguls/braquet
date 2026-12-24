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


def _engine(rows, today="2026-11-20"):
    from app.engine import Engine
    e = Engine.__new__(Engine)
    e.t, e.today, e.owner, e.accounts = {"mouvements": pd.DataFrame(rows)}, pd.Timestamp(today), frozenset({"dupont", "guillaume"}), {}
    return e


def test_every_linked_account_is_scanned():
    rows = []
    for m in ("2026-08", "2026-09", "2026-10", "2026-11"):
        rows += [{"date": f"{m}-05", "id_compte": "A", "libelle": "CARTE SPOTIFY P1", "montant": -7.0},
                 {"date": f"{m}-15", "id_compte": "B", "libelle": "Spotify", "montant": -12.0},
                 {"date": f"{m}-08", "id_compte": "B", "libelle": "Netflix", "montant": -14.0}]
    c = _engine(rows).subscription_calendar()
    assert sorted((s["nom"], s["id_compte"], s["montant"]) for s in c["series"]) == [("Netflix", "B", 14), ("Spotify", "A", 7), ("Spotify", "B", 12)]
    assert c["par_mois"] == 33 and [x["id"] for x in c["comptes"]] == ["A", "B"]


def test_subscription_moved_to_another_account_is_one_line():
    rows = [{"date": f"2026-{m:02d}-05", "id_compte": "A" if m < 10 else "B", "libelle": "Netflix", "montant": -14.0} for m in (8, 9, 10, 11)]
    assert [(s["nom"], s["nb"]) for s in _engine(rows).recurring()] == [("Netflix", 4)]


def test_top_ups_are_not_counted_twice():
    rows = [{"date": "2026-11-02", "id_compte": "CMB", "libelle": "vers REVOLUT PERSO de DUPONT GUILLAUME", "montant": -50.0},
            {"date": "2026-11-03", "id_compte": "REV", "libelle": "Payment from Dupont Guillaume", "montant": 50.0},
            {"date": "2026-11-06", "id_compte": "CMB", "libelle": "CARTE 06/11 REVOLUT 1234 DUBLIN", "montant": -30.0},
            {"date": "2026-11-06", "id_compte": "REV", "libelle": "Top-up by *1234", "montant": 30.0},
            {"date": "2026-11-07", "id_compte": "REV", "libelle": "Boulangerie", "montant": -12.0},
            {"date": "2026-11-08", "id_compte": "CMB", "libelle": "VIR MARTIN LEA", "montant": 12.0}]
    b = _engine(rows).budget("2026-11")
    assert b["depenses"] == 12 and b["revenus"] == 12 and b["epargne"] == 0


def test_revolut_labels():
    f = lambda s: r.own_transfer(s, ME)  # noqa: E731
    assert f("de DUPONT GUILLAUME Payment from Dupont Guillaume") == "Virement interne"
    assert f("de DUPONT GUILLAUME - Vacances Payment from Dupont Guillaume") == "Virement interne"
    assert f("ABC123 OBA topup from DUPONT GUILLAUME") == "Virement interne"
    assert f("Apple Pay Top-Up by *1234") == "Virement interne"
    assert f("Balance migration to another region or legal entity") == "Virement interne"
    assert f("cadeau Payment from Martin Lea") is None and f("From LEA MARTIN") is None
    assert r.nice("apple.com/bill") == "Apple" and r.nice("03-11-2026 / 30-11-2026 Basic Fit France") == "Basic-Fit"


def test_gym_paid_every_four_weeks():
    ds = ["2026-10-05", "2026-11-02", "2026-11-30"]
    s = r.detect(frame([(d, "03-11-2026 / 30-11-2026 Basic Fit France", -30.0, "Loisirs", "depense") for d in ds]), T)[0]
    assert s["prochain"] == pd.Timestamp("2026-12-28") and not s["retard"]
    assert s["par_an"] == 390 and s["par_mois"] == 32.5
    assert [e["date"].strftime("%m-%d") for e in r.month_events([s], "2027-01", T)] == ["01-25"]


def test_two_apple_subscriptions_stay_apart():
    rows = [{"date": f"2026-{m:02d}-08", "id_compte": "A", "libelle": "apple.com/bill", "montant": -22.0} for m in (8, 9, 10, 11)]
    rows += [{"date": f"2026-{m:02d}-15", "id_compte": "A", "libelle": "apple.com/bill", "montant": -2.99} for m in (8, 9, 10, 11)]
    e = _engine(rows)
    e.noms = {"apple com bill 22.00": "Claude"}
    assert sorted((s["nom"], s["montant"], s["nb"]) for s in e.recurring()) == [("Apple", 2.99, 4), ("Claude", 22, 4)]


def test_yearly_service_paid_once_is_shown_but_not_counted():
    rows = [{"date": "2026-04-25", "id_compte": "A", "libelle": "CARTE 25/04 AMAZON PRIME FR PAYLI1/", "montant": -30.0},
            {"date": "2026-10-24", "id_compte": "A", "libelle": "Playstation", "montant": -9.99},
            {"date": "2026-10-25", "id_compte": "A", "libelle": "Boulangerie", "montant": -9.0}]
    c = _engine(rows).subscription_calendar()
    assert [(x["nom"], x["montant"], x["si_annuel"]) for x in c["vus_une_fois"]] == [("Amazon Prime", 30, "2027-04-25")] and c["par_mois"] == 0


def test_salary_words_in_another_order():
    rows = [("2026-10-29", "VIR SOCIETE X SALAIRES ABC 10/26 1"), ("2026-11-27", "VIR SOCIETE X SALAIRES ABC 11/2026 2"),
            ("2026-09-30", "VIR SOCIETE X ABC SALAIRES 09/26 3"), ("2026-12-23", "VIR SOCIETE X ABC SALAIRES 12/26 4")]
    s = r.detect(frame([(d, x, 2000.0, "Revenus", "revenu") for d, x in rows]), T)
    assert len(s) == 1 and s[0]["nom"] == "Salaire" and s[0]["prochain"] > pd.Timestamp("2027-01-15")


def test_own_transfer_beats_a_keyword_rule_when_both_sides_are_seen():
    rows = [{"date": "2026-11-06", "id_compte": "CMB", "libelle": "VIR INST vers REVOLUT PERSO de DUPONT GUILLAUME - Airbnb", "montant": -750.0},
            {"date": "2026-11-05", "id_compte": "REV", "libelle": "de DUPONT GUILLAUME - Airbnb Payment from Dupont Guillaume", "montant": 750.0},
            {"date": "2026-11-08", "id_compte": "REV", "libelle": "Airbnb * ABC", "montant": -700.0}]
    e = _engine(rows)
    e.t["regles"] = pd.DataFrame([{"mot_cle": "airbnb", "categorie": "Vacances"}])
    b = e.budget("2026-11")
    assert b["depenses"] == 700 and b["revenus"] == 0


def test_service_declared_yearly_counts_per_month():
    e = _engine([{"date": "2026-04-25", "id_compte": "A", "libelle": "CARTE 25/04 AMAZON PRIME FR PAYLI1/", "montant": -30.0}])
    e.annuels = frozenset({"amazon prime"})
    c = e.subscription_calendar("2027-04")
    assert c["vus_une_fois"] == [] and c["par_mois"] == 2.5 and c["par_an"] == 30
    assert c["series"][0]["frequence"] == "annuel" and c["evenements"][0]["date"] == "2027-04-25"


def test_purchase_of_the_same_amount_is_not_a_transfer():
    rows = [{"date": "2026-11-05", "id_compte": "CMB", "libelle": "CARTE 04/11 RESTAURANT ENTRE X", "montant": -50.0},
            {"date": "2026-10-31", "id_compte": "CMB", "libelle": "vers REVOLUT PERSO de DUPONT GUILLAUME", "montant": -50.0},
            {"date": "2026-11-03", "id_compte": "REV", "libelle": "de DUPONT GUILLAUME Payment from Dupont Guillaume", "montant": 50.0}]
    e = _engine(rows)
    e.t["regles"] = pd.DataFrame([{"mot_cle": "restaurant entre", "categorie": "Charges", "sous_categorie": "Courses"}])
    assert e.budget("2026-11")["depenses"] == 50 and e.budget("2026-10")["depenses"] == 0


def test_project_followed_since_the_first_payment():
    e = _engine([{"date": "2026-10-26", "id_compte": "A", "libelle": "RET DAB VILLE", "montant": -500.0},
                 {"date": "2026-11-02", "id_compte": "A", "libelle": "VIR INST vers PAUL", "montant": -100.0},
                 {"date": "2026-11-20", "id_compte": "A", "libelle": "VIR INST vers PAUL", "montant": -10.0}])
    e.exceptions = {("2026-10-26", "RET DAB VILLE", -500.0): ("4L", "4L"), ("2026-11-02", "VIR INST vers PAUL", -100.0): ("4L", "4L")}
    e.suivis = [{"categorie": "4L", "poste": "4L", "budget": 1000.0, "hors_comptes": 175.0}]
    b = e.budget("2026-11")
    s = b["suivis"][0]
    assert (s["paye"], s["reste"], s["depuis"], len(s["paiements"])) == (775, 225, "2026-10-26", 2)
    assert {c["nom"]: c["valeur"] for c in b["categories"]} == {"4L": 100, "À catégoriser": 10}


def test_resale_is_neither_spending_nor_income():
    e = _engine([{"date": "2026-10-05", "id_compte": "A", "libelle": "CARTE 04/10 LEBONCOIN", "montant": -400.0},
                 {"date": "2026-11-10", "id_compte": "A", "libelle": "VIR leboncoin payout", "montant": 475.0},
                 {"date": "2026-11-12", "id_compte": "A", "libelle": "CARTE 11/11 BOULANGERIE", "montant": -5.0}])
    e.t["regles"] = pd.DataFrame([{"mot_cle": "leboncoin", "categorie": "Investissement", "sous_categorie": "Achat-revente"}])
    b = e.budget("2026-11")
    assert (b["revenus"], b["depenses"], b["precedent"]["depenses"]) == (0, 5, 0)
    i = b["investi"][0]
    assert (i["poste"], i["achete"], i["vendu"], i["difference"], len(i["operations"])) == ("Achat-revente", 400, 475, 75, 2)
