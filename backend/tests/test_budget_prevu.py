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
