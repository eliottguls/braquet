import datetime as dt

import pandas as pd
import pytest

from app import budget_prevu as bp

CFG = {"postes": [{"categorie": "Charges", "poste": "Courses", "prevu": 300, "reference": {"Nantes": 50}},
                  {"categorie": "Revenus", "poste": "Salaire", "prevu": 2000, "sens": "revenu"}],
       "lieux": [{"nom": "Nantes"}, {"nom": "Lyon"}], "regles": []}


def frame(rows):
    df = pd.DataFrame(rows, columns=["date", "montant", "categorie", "sous_categorie"])
    df["date"] = pd.to_datetime(df["date"])
    df["mois"] = df["date"].dt.strftime("%Y-%m")
    return df


def course(p, r="depense"):
    return next(x for g in p["groupes"] if g["sens"] == r for x in g["postes"])


def test_reference_used_without_statements():
    r = bp.compute(frame([]), bp.validate(CFG), None, dt.date(2026, 12, 22))
    assert course(r)["reel"] == {"Nantes": 50, "Lyon": None}
    assert r["depenses"]["prevu"] == 300 and r["solde"]["prevu"] == 1700


def test_real_average_is_split_at_moving_date():
    cfg = bp.validate({**CFG, "lieux": [{"nom": "Nantes"}, {"nom": "Lyon", "debut": "2027-03-01"}]})
    df = frame([("2027-01-01", -30, "Charges", "Courses"), ("2027-02-10", -30, "Charges", "Courses"),
                ("2027-03-01", -100, "Charges", "Courses"), ("2027-03-05", -7, "À catégoriser", None),
                ("2027-03-06", 500, "Virement interne", "Virement interne")])
    r = bp.compute(df, cfg, "2027-03", dt.date(2027, 3, 10))
    c = course(r)
    assert c["mois"] == 100 and c["reel"]["Lyon"] == 100           # moins d'un mois : total, pas d'extrapolation
    assert c["reel"]["Nantes"] == pytest.approx(60 / (59 / bp.MONTH), abs=0.01)
    assert r["depenses"]["mois"] == 107 and r["revenus"]["mois"] == 0  # à classer compté, virement interne exclu


def test_longest_keyword_first_and_bad_file():
    rows = bp.rule_rows({"regles": [{"mot": "carrefour", "categorie": "A", "poste": "a"},
                                    {"mot": "carrefour carburant", "categorie": "B", "poste": "b"}]})
    assert rows[0]["categorie"] == "B"
    with pytest.raises(ValueError):
        bp.validate({"x": 1})


def test_reference_kept_until_a_month_of_statements():
    df = frame([("2026-12-10", -5, "Charges", "Courses")])
    r = bp.compute(df, bp.validate(CFG), None, dt.date(2026, 12, 22))
    assert course(r)["reel"]["Nantes"] == 50 and course(r)["mois"] == 5
    assert r["lieux"][0]["source"] == "tableau"


def test_obvious_rules_never_beat_the_users():
    cfg = {"postes": [{"poste": "Courses", "categorie": "Charges"}, {"poste": "Vélo", "categorie": "Loisirs"}],
           "regles": [{"mot": "monoprix", "categorie": "Loisirs", "poste": "Vélo"}]}
    rows = {r["mot_cle"]: r["sous_categorie"] for r in bp.rule_rows(cfg)}
    assert rows["monoprix"] == "Vélo" and rows["klikego"] == "Vélo" and "crous" not in rows


def test_keyword_starts_a_word():
    assert bp.contient("station", "CARTE 11/11 STATION U") and not bp.contient("station", "Playstation")
    assert bp.contient("leclerc", "E.LECLERC") and bp.contient("esso ", "CARTE ESSO") and bp.contient("a b", "x A   B")


def _cfg(**k):
    return {"postes": [{"categorie": "Charges", "poste": "Courses"}, {"categorie": "4L", "poste": "4L"}], "regles": [], "exceptions": [], **k}


MV = {"date": "2026-11-09", "libelle": "VIR INST vers PAUL 1", "montant": -120.0}


def test_single_payment_leaves_the_others_alone():
    c = _cfg()
    bp.classer(c, "", "4L", "4L", MV, True)
    assert c["regles"] == [] and bp.exceptions(c) == {("2026-11-09", "VIR INST vers PAUL 1", -120.0): ("4L", "4L")}
    bp.classer(c, "vers paul", "Charges", "Courses", MV, False)     # changer d'avis : la règle remplace l'exception
    assert c["exceptions"] == [] and c["regles"][0]["mot"] == "vers paul"


def test_last_choice_wins_over_a_longer_old_rule():
    c = _cfg(regles=[{"mot": "vers paul 1", "categorie": "Charges", "poste": "Courses"}])
    bp.classer(c, "vers paul", "4L", "4L", MV, False)
    assert [r["mot"] for r in c["regles"]] == ["vers paul"] and c["exceptions"] == []


def test_file_keeps_exceptions_and_project():
    c = bp.validate({**CFG, "postes": CFG["postes"] + [{"categorie": "4L", "poste": "4L", "suivi": {"budget": 900}}],
                     "exceptions": [{**MV, "categorie": "4L", "poste": "4L"}]})
    assert c["postes"][-1]["suivi"] == {"budget": 900, "hors_comptes": 0} and len(c["exceptions"]) == 1


def test_resale_line_stays_out_of_the_totals():
    c = bp.validate({**CFG, "postes": CFG["postes"] + [{"categorie": bp.INVEST, "poste": "Achat-revente", "sens": "invest"}]})
    r = bp.compute(frame([("2026-11-02", -400, bp.INVEST, "Achat-revente"), ("2026-11-20", 475, bp.INVEST, "Achat-revente")]), c, "2026-11", dt.date(2026, 11, 30))
    assert course(r, "invest")["mois"] == 75 and r["depenses"]["mois"] == 0 and r["revenus"]["mois"] == 0
