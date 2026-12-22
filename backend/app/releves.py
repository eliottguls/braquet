"""Relevés CSV de banque et de courtier, ajoutés aux données du classeur à chaque import.

Rangement : un dossier « Relevés » à côté du classeur (ou data/releves pour un classeur déposé),
avec un sous-dossier par id_compte, par exemple Relevés/COURANT/2026-11.csv ou Relevés/PEA/historique.csv.

- Un fichier avec une colonne ISIN ou quantité est lu comme des opérations de bourse (onglet Opérations).
- Un fichier avec une colonne solde et sans libellé donne des soldes datés (onglet Soldes) ; un solde
  déjà saisi dans le classeur pour la même date l'emporte.
- Les autres sont lus comme des mouvements du compte (onglet Mouvements, écran Budget).
- Les exports qui se recouvrent ne créent pas de doublon : une ligne identique (date, libellé, montant)
  compte autant de fois que dans le fichier qui la contient le plus, Excel compris.
- Un fichier illisible donne un avertissement, jamais une erreur : le classeur reste la source de vérité.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import re
from collections import Counter
from pathlib import Path

import pandas as pd

from .importer import norm

MAX_BYTES = 5 * 1024 * 1024

DATE_COLS = ["date_operation", "date_de_l'operation", "date_de_l_operation", "dateop", "date_op", "date",
             "date_comptable", "date_de_comptabilisation", "booking_date", "date_d'execution", "date_execution"]
LABEL_COLS = ["libelle", "label", "libelle_operation", "libelle_de_l'operation", "detail_de_l'ecriture", "description",
              "libelle_simplifie", "details", "detail", "intitule", "nature"]
AMOUNT_COLS = ["montant", "amount", "montant_de_l'operation", "montant_de_l_operation", "montant_eur", "montant_euros",
               "montant_(eur)", "montant_operation", "montant_net", "montant_net_eur"]
DEBIT_COLS = ["debit", "debit_euros", "debit_eur", "debit_(eur)"]
CREDIT_COLS = ["credit", "credit_euros", "credit_eur", "credit_(eur)"]
CATEGORY_COLS = ["categorie", "category", "sous_categorie", "categoryparent"]
ISIN_COLS = ["isin", "code_isin", "code"]
QTY_COLS = ["quantite", "qte", "quantity", "nombre", "nb_titres", "nombre_de_titres", "nb_parts", "nombre_de_parts"]
PRICE_COLS = ["cours", "prix", "prix_unitaire", "cours_d'execution", "cours_execution", "price", "valeur_liquidative"]
FEES_COLS = ["frais", "commission", "courtage", "frais_de_courtage", "commissions"]
TYPE_COLS = ["operation", "type", "type_d'operation", "type_operation", "sens", "nature", "nature_de_l'operation"]
NAME_COLS = ["valeur", "libelle_valeur", "titre", "nom", "instrument", "produit", "support", "libelle"]

ISIN_RE = re.compile(r"\b([A-Z]{2}[A-Z0-9]{9}[0-9])\b")

# mot-clé (sans accents, minuscules) -> type d'opération, dans l'ordre de priorité
OP_KEYWORDS = [
    ("abondement", "abondement"), ("dividende", "dividende"), ("coupon", "dividende"), ("acompte", "dividende"),
    ("droits de garde", "frais"), ("interet", "intérêts"),
    ("achat", "achat"), ("souscription", "achat"), ("buy", "achat"), ("arbitrage entrant", "achat"),
    ("vente", "vente"), ("cession", "vente"), ("rachat", "vente"), ("sell", "vente"), ("arbitrage sortant", "vente"),
    ("retrait", "retrait"), ("versement", "dépôt"), ("depot", "dépôt"), ("apport", "dépôt"), ("virement", "virement"),
    ("frais", "frais"), ("commission", "frais"), ("taxe", "frais"),
]


def _ascii(s: str) -> str:
    return norm(s).replace("_", " ")


def _decode(content: bytes) -> str:
    for enc in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            return content.decode(enc)
        except UnicodeDecodeError:
            continue
    return content.decode("utf-8", "ignore")


def _rows(text: str) -> list[list[str]]:
    sample = "\n".join(text.splitlines()[:30])
    delim = max((";", ",", "\t", "|"), key=lambda d: sample.count(d))
    return [[c.strip() for c in r] for r in csv.reader(io.StringIO(text), delimiter=delim)]


def parse_date(v: str) -> dt.date | None:
    s = str(v or "").strip().split(" ")[0].split("T")[0]
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%Y/%m/%d"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def parse_amount(v: str) -> float | None:
    s = str(v or "").strip()
    if not s:
        return None
    neg = s.startswith("(") and s.endswith(")")
    s = re.sub(r"[^\d,.\-+]", "", s.replace("\u2212", "-"))
    if not re.search(r"\d", s):
        return None
    if "," in s and "." in s:      # 1.234,56 ou 1,234.56 : le dernier séparateur est décimal
        if s.rfind(",") > s.rfind("."):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    else:
        s = s.replace(",", ".")
        if s.count(".") > 1:
            head, _, tail = s.rpartition(".")
            s = head.replace(".", "") + "." + tail
    try:
        x = float(s)
    except ValueError:
        return None
    return -abs(x) if neg else x


def _find(header: list[str], candidates: list[str], exclude: set[int] = frozenset()) -> int | None:
    h = [norm(c) for c in header]
    for cand in candidates:
        for i, name in enumerate(h):
            if i not in exclude and name == cand:
                return i
    for cand in candidates:            # en-tête plus long qui commence pareil (ex. « montant (EUR) »)
        for i, name in enumerate(h):
            if i not in exclude and name.startswith(cand) and "valeur" not in name:
                return i
    return None


def parse_csv(content: bytes) -> dict:
    """Lit un export CSV. Renvoie {genre, lignes, avertissements} ; genre = mouvements | operations."""
    if len(content) > MAX_BYTES:
        return {"genre": None, "lignes": [], "avertissements": ["Fichier trop gros (plus de 5 Mo)."]}
    rows = _rows(_decode(content))
    head_i = next((i for i, r in enumerate(rows[:25]) if any(norm(c).startswith("date") for c in r) and len(r) >= 2), None)
    if head_i is None:
        return {"genre": None, "lignes": [], "avertissements": ["Aucune ligne d'en-tête avec une colonne de date."]}
    header = rows[head_i]
    di = _find(header, DATE_COLS)
    if di is None:
        di = next(i for i, c in enumerate(header) if norm(c).startswith("date") and "valeur" not in norm(c))
    isin_i, qty_i = _find(header, ISIN_COLS), _find(header, QTY_COLS)
    if isin_i is not None and norm(header[isin_i]) == "code" and qty_i is None:
        isin_i = None
    warnings: list[str] = []
    out: list[dict] = []
    if isin_i is not None or qty_i is not None:
        genre = "operations"
        ti = _find(header, TYPE_COLS, {di})
        ni = _find(header, NAME_COLS, {di, ti} - {None})
        pi, fi = _find(header, PRICE_COLS), _find(header, FEES_COLS)
        ai = _find(header, AMOUNT_COLS)
        for r in rows[head_i + 1:]:
            if len(r) <= di or not (d := parse_date(r[di])):
                continue
            g = lambda i: r[i] if i is not None and i < len(r) else ""  # noqa: E731
            text = " ".join(x for x in (g(ti), g(ni)) if x)
            low = _ascii(text)
            typ = next((t for k, t in OP_KEYWORDS if k in low), None)
            amount = parse_amount(g(ai))
            if typ == "virement":
                typ = "retrait" if (amount or 0) < 0 else "dépôt"
            if typ is None:
                warnings.append(f"Ligne du {d.strftime('%d/%m/%Y')} ignorée : type d'opération non reconnu (« {text[:60]} »).")
                continue
            isin = (g(isin_i) or "").strip().upper() or None
            if not isin and (m := ISIN_RE.search(text.upper())):
                isin = m.group(1)
            q = parse_amount(g(qty_i))
            p = parse_amount(g(pi))
            f = abs(parse_amount(g(fi)) or 0.0)
            net = abs(amount) if amount is not None else None
            gross = abs(q) * abs(p) if q and p else None
            if typ in ("achat", "vente"):
                if gross is None and net is None:
                    warnings.append(f"Ligne du {d.strftime('%d/%m/%Y')} ignorée : ni montant ni quantité × cours.")
                    continue
                if gross is None:
                    gross = net - f if typ == "achat" else net + f
                elif not f and net is not None:
                    f = max(0.0, round(net - gross if typ == "achat" else gross - net, 2))
                if not isin:
                    warnings.append(f"{typ.capitalize()} du {d.strftime('%d/%m/%Y')} ignoré : ISIN introuvable.")
                    continue
                m_ = round(gross, 2)
            else:
                if net is None:
                    warnings.append(f"Ligne du {d.strftime('%d/%m/%Y')} ignorée : montant manquant.")
                    continue
                m_ = round(net, 2)
            out.append({"date": d, "type": typ, "isin": isin if typ in ("achat", "vente", "dividende") else None,
                        "quantite": abs(q) if q and typ in ("achat", "vente") else None,
                        "prix_unitaire": abs(p) if p and typ in ("achat", "vente") else None,
                        "montant": m_, "frais": round(f, 2) if f else None,
                        "libelle": text[:120] or None, "nom": (g(ni) or None)})
    elif _find(header, ["solde", "solde_eur", "balance"]) is not None and _find(header, LABEL_COLS, {di}) is None:
        # soldes datés (ex. synchronisation bancaire) -> onglet Soldes
        genre = "soldes"
        si = _find(header, ["solde", "solde_eur", "balance"])
        for r in rows[head_i + 1:]:
            if len(r) <= max(di, si) or not (d := parse_date(r[di])):
                continue
            v = parse_amount(r[si])
            if v is not None:
                out.append({"date": d, "solde": round(v, 2)})
    else:
        genre = "mouvements"
        li = _find(header, LABEL_COLS, {di})
        ai, de, cr = _find(header, AMOUNT_COLS), _find(header, DEBIT_COLS), _find(header, CREDIT_COLS)
        ci = _find(header, CATEGORY_COLS)
        if li is None or (ai is None and de is None and cr is None):
            return {"genre": None, "lignes": [], "avertissements": ["Colonnes libellé ou montant introuvables."]}
        for r in rows[head_i + 1:]:
            if len(r) <= di or not (d := parse_date(r[di])):
                continue
            g = lambda i: r[i] if i is not None and i < len(r) else ""  # noqa: E731
            if ai is not None:
                m_ = parse_amount(g(ai))
            else:
                dv, cv = parse_amount(g(de)), parse_amount(g(cr))
                m_ = (abs(cv) if cv else 0.0) - (abs(dv) if dv else 0.0) if (dv or cv) else None
            if m_ is None or abs(m_) < 0.005:
                continue
            lib = re.sub(r"\s+", " ", g(li)).strip()
            out.append({"date": d, "libelle": lib or "(sans libellé)", "montant": round(m_, 2),
                        "categorie_banque": (g(ci) or None)})
    if not out and not warnings:
        warnings.append("Aucune ligne datée trouvée.")
    return {"genre": genre, "lignes": out, "avertissements": warnings}


def _fp_mv(r) -> tuple:
    return (pd.Timestamp(r["date"]).date(), re.sub(r"\s+", " ", str(r["libelle"]).lower()).strip(), round(float(r["montant"]), 2))


def _fp_op(r) -> tuple:
    q = r.get("quantite")
    return (pd.Timestamp(r["date"]).date(), r["type"], r.get("isin") or None,
            round(float(q), 4) if q is not None and not pd.isna(q) else None, round(float(r["montant"]), 2))


def _fp_sol(r) -> tuple:
    return (pd.Timestamp(r["date"]).date(),)


def scan(folder: Path) -> list[dict]:
    """Fichiers présents, par sous-dossier, avec ce qu'ils contiennent."""
    out = []
    if not folder.is_dir():
        return out
    for sub in sorted(p for p in folder.iterdir() if p.is_dir()):
        for f in sorted(sub.glob("*.csv")) + sorted(sub.glob("*.CSV")):
            res = parse_csv(f.read_bytes())
            dates = [x["date"] for x in res["lignes"]]
            out.append({"compte": sub.name, "fichier": f.name, "genre": res["genre"], "lignes": len(res["lignes"]),
                        "debut": min(dates).isoformat() if dates else None, "fin": max(dates).isoformat() if dates else None,
                        "avertissements": res["avertissements"][:5], "_res": res})
    return out


def merge_into(tables: dict[str, pd.DataFrame], folder: Path, rep) -> dict:
    """Ajoute aux tables les lignes des relevés absentes du classeur. Renvoie un résumé."""
    files = scan(folder)
    if not files:
        return {"fichiers": 0, "mouvements": 0, "operations": 0}
    ids = set(tables["comptes"]["id_compte"].dropna()) if len(tables.get("comptes", [])) else set()
    added = {"mouvements": 0, "operations": 0, "soldes": 0}
    by_acc: dict[tuple[str, str], list[Counter]] = {}
    rows_by_fp: dict[tuple, dict] = {}
    for f in files:
        label = f"Relevés/{f['compte']}/{f['fichier']}"
        for w in f["avertissements"]:
            rep.warn("Relevés", None, label, w)
        if f["compte"] not in ids:
            rep.warn("Relevés", None, label, f"Le dossier « {f['compte']} » ne correspond à aucun id_compte de l'onglet Comptes : fichier ignoré.")
            continue
        if not f["genre"]:
            continue
        fp = {"operations": _fp_op, "soldes": _fp_sol}.get(f["genre"], _fp_mv)
        c = Counter()
        for r in f["_res"]["lignes"]:
            k = fp(r)
            c[k] += 1
            rows_by_fp.setdefault((f["compte"], f["genre"], k), r)
        by_acc.setdefault((f["compte"], f["genre"]), []).append(c)

    sup = tables["supports"]
    known_isins = set(sup["isin"].dropna()) if len(sup) else set()
    new_supports = []
    for (acc, genre), counters in by_acc.items():
        key = {"operations": "operations", "soldes": "soldes"}.get(genre, "mouvements")
        df = tables[key]
        fp = {"operations": _fp_op, "soldes": _fp_sol}.get(genre, _fp_mv)
        existing = Counter(fp(r) for r in df[df["id_compte"] == acc].to_dict("records")
                           if r.get("date") is not None and r.get("montant") is not None) if len(df) else Counter()
        want: Counter = Counter()
        for c in counters:
            for k, n in c.items():
                want[k] = max(want[k], n)
        new_rows = []
        for k, n in want.items():
            for _ in range(n - existing.get(k, 0)):
                r = dict(rows_by_fp[(acc, genre, k)])
                if genre == "operations":
                    if r.get("isin") and r["isin"] not in known_isins:
                        known_isins.add(r["isin"])
                        new_supports.append({"isin": r["isin"], "nom": r.get("nom") or r["isin"], "cours_auto": "non"})
                        rep.warn("Relevés", None, "isin", f"{r['isin']} ({r.get('nom') or 'sans nom'}) ajouté depuis un relevé : "
                                 "ajoute-le dans Supports avec son ticker et sa classe pour avoir son cours.")
                    new_rows.append({"date": r["date"], "id_compte": acc, "type": r["type"], "isin": r.get("isin"),
                                     "quantite": r.get("quantite"), "prix_unitaire": r.get("prix_unitaire"),
                                     "montant": r["montant"], "frais": r.get("frais"), "devise": "EUR",
                                     "libelle": r.get("libelle")})
                elif genre == "soldes":
                    new_rows.append({"date": r["date"], "id_compte": acc, "solde": r["solde"], "source": "Relevé"})
                else:
                    new_rows.append({"date": r["date"], "id_compte": acc, "libelle": r["libelle"], "montant": r["montant"],
                                     "categorie": None, "categorie_banque": r.get("categorie_banque")})
        if new_rows:
            extra = pd.DataFrame(new_rows)
            start = int(df["_ligne"].max()) + 1 if len(df) and "_ligne" in df else 2
            extra["_ligne"] = range(start, start + len(extra))
            for col in df.columns:
                if col not in extra:
                    extra[col] = None
            tables[key] = pd.concat([df, extra[[c for c in df.columns] + [c for c in extra.columns if c not in df.columns]]],
                                    ignore_index=True)
            added[key] += len(new_rows)
    if new_supports:
        extra = pd.DataFrame(new_supports)
        for col in sup.columns:
            if col not in extra:
                extra[col] = None
        tables["supports"] = pd.concat([sup, extra[sup.columns]], ignore_index=True)
    rep.counts["Relevés (lignes ajoutées)"] = added["mouvements"] + added["operations"] + added["soldes"]
    return {"fichiers": len(files), **added}
