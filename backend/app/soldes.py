"""Soldes saisis à la main (livret, épargne salariale) : liste, correction, suppression.

Un compte = un dossier de data/releves avec `saisie-soldes.csv` (date;solde). Avant chaque changement,
l'ancienne version est copiée dans data/corbeille : rien n'est perdu.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import json
import shutil
from pathlib import Path

FICHIER = "saisie-soldes.csv"


def lire(dossier: Path) -> dict[str, float]:
    p = dossier / FICHIER
    if not p.is_file():
        return {}
    rows = csv.DictReader(io.StringIO(p.read_text(encoding="utf-8-sig")), delimiter=";")
    return {r["date"]: float(r["solde"].replace(",", ".")) for r in rows if r.get("date") and r.get("solde")}


def _ecrire(dossier: Path, soldes: dict[str, float]) -> None:
    lignes = "".join(f"{d};{v:.2f}\n" for d, v in sorted(soldes.items()))
    (dossier / FICHIER).write_text("date;solde\n" + lignes, encoding="utf-8")


def lister(racine: Path) -> list[dict]:
    out = []
    for d in sorted(p for p in racine.iterdir() if p.is_dir()) if racine.is_dir() else []:
        s = lire(d)
        if not s:
            continue
        info = d / "compte.json"
        c = json.loads(info.read_text(encoding="utf-8")) if info.is_file() else {}
        out.append({"id_compte": d.name, "nom": c.get("nom") or d.name, "type": c.get("type"),
                    "saisies": [{"date": k, "solde": v} for k, v in sorted(s.items(), reverse=True)]})
    return out


def _garder(dossier: Path, corbeille: Path) -> Path:
    cible = corbeille / f"{dt.datetime.now():%Y%m%d-%H%M%S-%f}_{dossier.name}"
    shutil.copytree(dossier, cible)
    return cible


def restaurer(dossier: Path, copie: Path) -> None:
    """Remet la version d'avant, si la relecture des données a échoué."""
    shutil.copytree(copie, dossier, dirs_exist_ok=True)


def enregistrer(dossier: Path, corbeille: Path, date: str, solde: float, ancienne: str | None = None) -> Path:
    """Corrige ou ajoute le solde d'un jour. `ancienne` : la date corrigée, si elle change."""
    s = lire(dossier)
    if ancienne is not None and ancienne not in s:
        raise KeyError(ancienne)
    if date != ancienne and date in s:
        raise ValueError(date)
    copie = _garder(dossier, corbeille)
    s.pop(ancienne, None)
    s[date] = solde
    _ecrire(dossier, s)
    return copie


def supprimer(dossier: Path, corbeille: Path, date: str) -> tuple[Path, bool]:
    """Retire un solde. Sans autre solde ni autre relevé, le compte disparaît aussi (renvoie True)."""
    s = lire(dossier)
    del s[date]
    copie = _garder(dossier, corbeille)
    if s:
        _ecrire(dossier, s)
        return copie, False
    (dossier / FICHIER).unlink()
    if {p.name for p in dossier.iterdir()} <= {"compte.json"}:
        shutil.rmtree(dossier)
        return copie, True
    return copie, False
