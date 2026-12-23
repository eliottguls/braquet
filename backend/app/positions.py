"""Positions d'un PEA ou d'un compte-titres, lues dans un export ou un tableau collé.

La DSP2 ne donne pas accès aux titres : on enregistre des photos datées du portefeuille dans
Relevés/<id_compte>/positions-AAAA-MM-JJ.csv. La première photo ouvre les lignes au prix de revient ;
chaque photo suivante est traduite en achats et ventes à partir des écarts de quantité.
Si le compte a de vraies opérations (classeur ou historique du courtier), les photos sont ignorées.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import re
from pathlib import Path

from .importer import norm

FIELDS = ["date", "isin", "nom", "quantite", "pru", "cours", "ticker"]
ISIN_RE = re.compile(r"\b([A-Z]{2}[A-Z0-9]{9}[0-9])\b")
COLS = {
    "isin": ["isin", "code_isin", "code"],
    "nom": ["name", "nom", "libelle", "valeur", "titre", "support", "label"],
    "quantite": ["quantity", "quantite", "qte", "nombre", "nb_titres"],
    "pru": ["buyingprice", "pru", "prix_de_revient", "px._revient", "px_revient", "prix_revient"],
    "cours": ["lastprice", "cours", "dernier", "last"],
}


def _col(header: list[str], names: list[str]) -> int | None:
    h = [norm(c).strip('"') for c in header]
    for n in names:
        if n in h:
            return h.index(n)
    for n in names:
        for i, c in enumerate(h):
            if len(n) > 2 and c.startswith(n):
                return i
    return None


def parse(text: str) -> tuple[list[dict], list[str]]:
    """Renvoie (positions, avertissements)."""
    from .releves import _rows, parse_amount
    rows = _rows(text)
    head = idx = None
    for i, r in enumerate(rows[:25]):
        c = {k: _col(r, v) for k, v in COLS.items()}
        if c["quantite"] is not None and c["pru"] is not None:
            head, idx = i, c
            break
    if head is None:
        return [], ["Colonnes quantité et prix de revient (PRU) introuvables : garde la ligne des titres de colonnes."]
    out: dict[str, dict] = {}
    warns: list[str] = []
    for r in rows[head + 1:]:
        g = lambda k: r[idx[k]] if idx[k] is not None and idx[k] < len(r) else ""  # noqa: E731
        q, pru, cours = (parse_amount(g(k)) for k in ("quantite", "pru", "cours"))
        if not q or q <= 0 or pru is None:
            continue
        name = re.sub(r"\s+", " ", g("nom")).strip()
        m = ISIN_RE.search(g("isin").upper()) or ISIN_RE.search(" ".join(r).upper())
        if not m:
            warns.append(f"« {name or 'Ligne sans nom'} » ignorée : code ISIN absent.")
            continue
        isin = m.group(1)
        name = name.replace(isin, "").strip(" ()-") or isin
        if isin in out:
            warns.append(f"{name} : deux lignes pour le même titre, seule la première est gardée.")
            continue
        out[isin] = {"isin": isin, "nom": name[:80], "quantite": q, "pru": pru, "cours": cours or pru, "ticker": ""}
    if not out and not warns:
        warns.append("Aucune position trouvée.")
    return list(out.values()), warns


def find_ticker(isin: str, price: float) -> str:
    """Ticker Euronext Paris du titre sur Yahoo, retenu seulement si son cours colle à celui de la banque."""
    try:
        import yfinance as yf
        for q in yf.Search(isin, max_results=8, news_count=0).quotes:
            sym = q.get("symbol") or ""
            if not sym.endswith(".PA"):
                continue
            close = yf.Ticker(sym).history(period="5d", auto_adjust=False)["Close"].dropna()
            if len(close) and price and abs(float(close.iloc[-1]) / price - 1) < 0.08:
                return sym
    except Exception:  # hors ligne ou titre inconnu : le cours de la banque sert
        pass
    return ""


def save(folder: Path, day: dt.date, rows: list[dict]) -> Path:
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=FIELDS, delimiter=";", lineterminator="\n")
    w.writeheader()
    for r in rows:
        w.writerow({**r, "date": day.isoformat()})
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / f"positions-{day.isoformat()}.csv"
    p.write_text(out.getvalue(), encoding="utf-8")
    return p


def load(folder: Path) -> list[tuple[dt.date, dict[str, dict]]]:
    snaps = []
    for p in sorted(folder.glob("positions-????-??-??.csv")):
        try:
            day = dt.date.fromisoformat(p.stem[10:])
            rows = {}
            for r in csv.DictReader(io.StringIO(p.read_text(encoding="utf-8-sig")), delimiter=";"):
                rows[r["isin"]] = {**r, **{k: float(r[k]) for k in ("quantite", "pru", "cours")}}
            snaps.append((day, rows))
        except (ValueError, KeyError, TypeError):
            continue
    return snaps


def to_operations(snaps: list[tuple[dt.date, dict[str, dict]]]) -> tuple[list[dict], list[dict], dict[str, dict]]:
    """Photos -> (opérations, cours relevés, supports)."""
    ops, quotes, sup = [], [], {}
    prev: dict[str, dict] = {}
    for day, cur in snaps:
        for isin, r in cur.items():
            old = sup.get(isin, {})
            sup[isin] = {"isin": isin, "nom": r["nom"], "ticker": r.get("ticker") or old.get("ticker") or None}
            quotes.append({"date": day, "isin": isin, "valeur": r["cours"], "source": "Positions"})
        for isin in sorted(set(prev) | set(cur)):
            a, b = prev.get(isin), cur.get(isin)
            dq = (b["quantite"] if b else 0.0) - (a["quantite"] if a else 0.0)
            if abs(dq) < 1e-9:
                continue
            ref = b or a
            if dq > 0:
                price = b["pru"]
                if a:   # prix moyen des titres ajoutés, déduit de l'évolution du PRU
                    price = (b["quantite"] * b["pru"] - a["quantite"] * a["pru"]) / dq
                    if price <= 0:
                        price = b["cours"]
            else:
                price = ref["cours"]
            ops.append({"date": day, "type": "achat" if dq > 0 else "vente", "isin": isin, "quantite": abs(dq),
                        "prix_unitaire": round(price, 6), "montant": round(abs(dq) * price, 2),
                        "libelle": "Déduit des positions"})
        prev = cur
    return ops, quotes, sup


def classe(name: str) -> str:
    """Classe devinée d'après le nom ; à corriger dans l'onglet Supports si besoin."""
    n = norm(name)
    for words, c in ((("oblig", "bond"), "obligation"), (("monetaire", "ester", "overnight"), "monétaire"),
                     (("immobilier", "scpi", "reit"), "immobilier")):
        if any(w in n for w in words):
            return c
    return "action"
