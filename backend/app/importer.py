"""Lecture et validation du classeur Excel d'import.

Le classeur est la source de vérité : chaque import remplace toutes les données.
Un import n'écrit rien tant qu'il reste une erreur bloquante.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import unicodedata
from dataclasses import dataclass, field

import pandas as pd


def norm(s: object) -> str:
    """Nom d'onglet ou d'en-tête sans accents, en minuscules, espaces remplacés par _."""
    txt = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return txt.strip().lower().replace(" ", "_").replace("-", "_")


# (nom interne, en-têtes acceptés après norm(), type, obligatoire)
STR, DATE, NUM, PCT, INT, ANY = "str", "date", "num", "pct", "int", "any"

SPECS: dict[str, dict] = {
    "comptes": {"label": "Comptes", "required": True, "cols": [
        ("id_compte", ["id_compte"], STR, True),
        ("nom", ["nom"], STR, True),
        ("etablissement", ["etablissement"], STR, False),
        ("type", ["type"], STR, True),
        ("poche", ["poche"], STR, False),
        ("frais_enveloppe", ["frais_enveloppe_%", "frais_enveloppe"], PCT, False),
        ("date_ouverture", ["date_ouverture"], DATE, False),
        ("proprietaire", ["proprietaire"], STR, False),
        ("entite", ["entite"], STR, False),
        ("taux", ["taux_%", "taux"], PCT, False),
        ("plafond", ["plafond_", "plafond", "plafond_eur"], NUM, False),
        ("disponibilite", ["disponibilite"], STR, False),
        ("remarque", ["remarque"], STR, False),
        # compte repris en cours de route : ce qui s'est passé avant la première opération connue
        ("reprise_au", ["reprise_au"], DATE, False),
        ("gains_anterieurs", ["gains_anterieurs"], NUM, False),
        ("frais_anterieurs", ["frais_anterieurs"], NUM, False),
        ("solde_constant", ["solde_constant"], INT, False),
    ]},
    "operations": {"label": "Opérations", "required": True, "cols": [
        ("date", ["date"], DATE, True),
        ("id_compte", ["id_compte"], STR, True),
        ("type", ["type"], STR, True),
        ("isin", ["isin"], STR, False),
        ("quantite", ["quantite"], NUM, False),
        ("prix_unitaire", ["prix_unitaire"], NUM, False),
        ("montant", ["montant"], NUM, True),
        ("frais", ["frais"], NUM, False),
        ("devise", ["devise"], STR, False),
        ("libelle", ["libelle"], STR, False),
    ]},
    "soldes": {"label": "Soldes", "required": True, "cols": [
        ("date", ["date"], DATE, True),
        ("id_compte", ["id_compte"], STR, True),
        ("solde", ["solde"], NUM, True),
        ("source", ["source"], STR, False),
    ]},
    "supports": {"label": "Supports", "required": True, "cols": [
        ("isin", ["isin"], STR, True),
        ("ticker", ["ticker"], STR, False),
        ("nom", ["nom"], STR, False),
        ("classe", ["classe"], STR, False),
        ("ter", ["ter_%", "ter"], PCT, False),
        ("zone", ["zone"], STR, False),
        ("secteur", ["secteur"], STR, False),
        ("taille", ["taille"], STR, False),
        ("devise", ["devise"], STR, False),
        ("cours_auto", ["cours_auto"], STR, False),
    ]},
    "valeurs_manuelles": {"label": "Valeurs_manuelles", "required": False, "cols": [
        ("date", ["date"], DATE, True),
        ("id_compte", ["id_compte"], STR, False),
        ("isin", ["isin"], STR, False),
        ("valeur", ["valeur"], NUM, True),
        ("source", ["source"], STR, False),
    ]},
    "objectifs": {"label": "Objectifs", "required": True, "cols": [
        ("poche", ["poche"], STR, True),
        ("nom", ["nom"], STR, False),
        ("montant_cible", ["montant_cible"], NUM, False),
        ("date_cible", ["date_cible"], DATE, False),
        ("part_du_solde", ["part_du_solde_%", "part_du_solde"], PCT, False),
        ("versement_fixe", ["versement_fixe"], NUM, False),
        ("versement_mensuel", ["versement_mensuel"], NUM, False),
        ("rendement_vise", ["rendement_vise_%", "rendement_vise"], PCT, False),
        ("profil_risque", ["profil_risque"], STR, False),
        ("supports_adaptes", ["supports_adaptes"], STR, False),
        ("regle_de_gestion", ["regle_de_gestion"], STR, False),
    ]},
    "credits": {"label": "Crédits", "required": False, "cols": [
        ("id_compte", ["id_compte"], STR, True),
        ("montant", ["montant"], NUM, True),
        ("taux", ["taux_%", "taux"], PCT, True),
        ("duree_mois", ["duree_mois"], INT, True),
        ("date_debut", ["date_debut"], DATE, True),
        ("assurance_mensuelle", ["assurance_mensuelle"], NUM, False),
        ("bien_lie", ["bien_lie"], STR, False),
    ]},
    "mouvements": {"label": "Mouvements", "required": False, "cols": [
        ("date", ["date"], DATE, True),
        ("id_compte", ["id_compte"], STR, True),
        ("libelle", ["libelle"], STR, True),
        ("montant", ["montant"], NUM, True),
        ("categorie", ["categorie"], STR, False),
        ("categorie_banque", ["categorie_banque"], STR, False),
    ]},
    "regles": {"label": "Règles", "required": False, "cols": [
        ("mot_cle", ["mot_cle"], STR, True),
        ("categorie", ["categorie"], STR, True),
        ("sous_categorie", ["sous_categorie"], STR, False),
    ]},
    "allocation_cible": {"label": "Allocation_cible", "required": False, "cols": [
        ("classe", ["classe"], STR, True),
        ("part_cible", ["part_cible_%", "part_cible"], PCT, True),
    ]},
    "hypotheses": {"label": "Hypothèses", "required": True, "cols": [
        ("cle", ["cle"], STR, True),
        ("libelle", ["libelle"], STR, False),
        ("valeur", ["valeur"], ANY, False),
        ("commentaire", ["commentaire"], STR, False),
        ("source", ["source"], STR, False),
    ]},
}

ACCOUNT_TYPES = ["Livret A", "LDDS", "LEP", "Livret Jeune", "Livret", "PEL", "PEA", "CTO", "Assurance-vie",
                 "PER", "PERCOL", "PEE", "Compte courant", "Crypto", "Immobilier", "Crédit"]
OP_TYPES = ["dépôt", "retrait", "achat", "vente", "dividende", "intérêts", "frais", "abondement"]
CLASSES = ["action", "obligation", "monétaire", "fonds euros", "crypto", "or", "immobilier"]


@dataclass
class Report:
    errors: list[dict] = field(default_factory=list)
    warnings: list[dict] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)

    def err(self, sheet, row, column, message):
        self.errors.append({"onglet": sheet, "ligne": row, "colonne": column, "message": message})

    def warn(self, sheet, row, column, message):
        self.warnings.append({"onglet": sheet, "ligne": row, "colonne": column, "message": message})

    @property
    def ok(self) -> bool:
        return not self.errors

    def as_dict(self) -> dict:
        return {"ok": self.ok, "erreurs": self.errors, "avertissements": self.warnings,
                "lignes": self.counts}


def _is_blank(v) -> bool:
    if v is None:
        return True
    if isinstance(v, float) and pd.isna(v):
        return True
    if isinstance(v, str) and not v.strip():
        return True
    try:
        return bool(pd.isna(v))
    except (TypeError, ValueError):
        return False


def _to_date(v):
    if isinstance(v, dt.datetime):
        return v.date()
    if isinstance(v, dt.date):
        return v
    if isinstance(v, pd.Timestamp):
        return v.date()
    if isinstance(v, (int, float)):
        # numéro de série Excel
        return (dt.datetime(1899, 12, 30) + dt.timedelta(days=float(v))).date()
    s = str(v).strip()
    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y"):
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(s)


def _to_num(v) -> float:
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    s = str(v).strip().replace("\u202f", "").replace("\xa0", "").replace(" ", "")
    s = s.replace("€", "").replace("%", "")
    s = s.replace(",", ".")
    return float(s)


def read_workbook(content: bytes | None, filename: str = "import.xlsx",
                  releves_dir: "str | None" = None) -> tuple[dict[str, pd.DataFrame], Report, str]:
    """Lit le classeur, valide chaque onglet et renvoie des tables propres.

    Sans classeur (content = None), les données viennent seulement des dossiers de relevés."""
    rep = Report()
    sha = hashlib.sha256(content or b"").hexdigest()
    try:
        sheets = {} if content is None else pd.read_excel(io.BytesIO(content), sheet_name=None, header=0, dtype=object,
                               engine="openpyxl")
    except Exception as exc:  # fichier illisible
        rep.err("(fichier)", None, None, f"Fichier illisible : {exc}")
        return {}, rep, sha

    by_norm = {norm(name): df for name, df in sheets.items()}
    tables: dict[str, pd.DataFrame] = {}

    for key, spec in SPECS.items():
        label = spec["label"]
        df = by_norm.get(key)
        cols = spec["cols"]
        if df is None:
            if spec["required"] and content is not None:
                rep.err(label, None, None, "Onglet manquant.")
            tables[key] = pd.DataFrame(columns=[c[0] for c in cols], dtype=object)
            continue
        header_map = {norm(h): h for h in df.columns}
        rename = {}
        for internal, accepted, _typ, req in cols:
            found = next((header_map[a] for a in accepted if a in header_map), None)
            if found is None:
                if req:
                    rep.err(label, 1, internal, "Colonne obligatoire absente.")
                continue
            rename[found] = internal
        df = df.rename(columns=rename)
        for internal, *_ in cols:
            if internal not in df.columns:
                df[internal] = None
        df = df[[c[0] for c in cols]].copy()
        df["_ligne"] = range(2, len(df) + 2)

        # lignes entièrement vides ou ligne « Total »
        data_cols = [c[0] for c in cols]
        keep = []
        for _, r in df.iterrows():
            vals = [r[c] for c in data_cols]
            if all(_is_blank(v) for v in vals):
                keep.append(False)
                continue
            first = vals[0]
            keep.append(not (isinstance(first, str) and first.strip().lower() == "total"))
        df = df[keep].reset_index(drop=True)

        # conversion des types
        for internal, _acc, typ, req in cols:
            out = []
            for _, r in df.iterrows():
                v = r[internal]
                if _is_blank(v):
                    if req:
                        rep.err(label, int(r["_ligne"]), internal, "Valeur obligatoire manquante.")
                    out.append(None)
                    continue
                try:
                    if typ == STR:
                        out.append(str(v).strip())
                    elif typ == DATE:
                        out.append(_to_date(v))
                    elif typ == NUM:
                        out.append(_to_num(v))
                    elif typ == INT:
                        out.append(int(round(_to_num(v))))
                    elif typ == PCT:
                        x = _to_num(v)
                        if abs(x) > 1:
                            rep.warn(label, int(r["_ligne"]), internal,
                                     f"{x} lu comme {x} % (attendu en fraction, ex. 0,017).")
                            x = x / 100
                        out.append(x)
                    else:
                        out.append(v if not isinstance(v, (dt.datetime, pd.Timestamp)) else _to_date(v))
                except (ValueError, TypeError):
                    rep.err(label, int(r["_ligne"]), internal, f"Valeur illisible : « {v} ».")
                    out.append(None)
            df[internal] = pd.Series(out, index=df.index, dtype=object)
        tables[key] = df
        rep.counts[label] = len(df)

    if rep.errors and not tables:
        return tables, rep, sha
    if releves_dir and "comptes" in tables:
        from .releves import merge_into
        merge_into(tables, releves_dir, rep)
    _cross_checks(tables, rep)
    return tables, rep, sha


def _cross_checks(t: dict[str, pd.DataFrame], rep: Report) -> None:
    comptes = t["comptes"]
    ids = set()
    for _, r in comptes.iterrows():
        cid = r["id_compte"]
        if cid is None:
            continue
        if cid in ids:
            rep.err("Comptes", int(r["_ligne"]), "id_compte", f"id_compte « {cid} » en double.")
        ids.add(cid)
        if r["type"] and r["type"] not in ACCOUNT_TYPES:
            rep.warn("Comptes", int(r["_ligne"]), "type", f"Type « {r['type']} » non prévu : traité comme un compte d'épargne.")

    types_by_id = dict(zip(comptes["id_compte"], comptes["type"]))
    isins = set(x for x in t["supports"]["isin"] if x)

    for key, label in (("operations", "Opérations"), ("soldes", "Soldes"),
                       ("valeurs_manuelles", "Valeurs_manuelles"), ("credits", "Crédits"),
                       ("mouvements", "Mouvements")):
        for _, r in t[key].iterrows():
            cid = r.get("id_compte")
            if cid and cid not in ids:
                rep.err(label, int(r["_ligne"]), "id_compte", f"id_compte « {cid} » absent de l'onglet Comptes.")

    for _, r in t["valeurs_manuelles"].iterrows():
        if not r["id_compte"] and not r["isin"]:
            rep.err("Valeurs_manuelles", int(r["_ligne"]), "id_compte", "Renseigne un id_compte ou un isin.")
        if r["isin"] and r["isin"] not in isins:
            rep.err("Valeurs_manuelles", int(r["_ligne"]), "isin", f"ISIN « {r['isin']} » absent de l'onglet Supports.")

    seen = {}
    held: dict[tuple, float] = {}
    ops = t["operations"].copy()
    if len(ops):
        ops["_d"] = ops["date"].map(lambda d: d or dt.date.min)
        ops = ops.sort_values(["_d", "_ligne"])
    for _, r in ops.iterrows():
        line = int(r["_ligne"])
        typ = r["type"]
        if typ and typ not in OP_TYPES:
            rep.err("Opérations", line, "type", f"Type « {typ} » inconnu (attendu : {', '.join(OP_TYPES)}).")
            continue
        if r["montant"] is not None and r["montant"] < 0:
            rep.err("Opérations", line, "montant", "Montant négatif : saisis-le en positif, le type donne le sens.")
        if typ in ("achat", "vente", "dividende") and not r["isin"]:
            rep.err("Opérations", line, "isin", f"Un(e) {typ} doit préciser l'ISIN.")
        if r["isin"] and r["isin"] not in isins:
            rep.err("Opérations", line, "isin", f"ISIN « {r['isin']} » absent de l'onglet Supports.")
        if typ in ("achat", "vente"):
            q = r["quantite"]
            if q is None or q <= 0:
                rep.err("Opérations", line, "quantite", "Quantité positive obligatoire pour un achat ou une vente.")
            else:
                k = (r["id_compte"], r["isin"])
                held[k] = held.get(k, 0.0) + (q if typ == "achat" else -q)
                if held[k] < -1e-9:
                    rep.err("Opérations", line, "quantite", "Vente supérieure à la quantité détenue à cette date.")
        fp = (r["date"], r["id_compte"], typ, r["isin"], r["quantite"], r["montant"])
        if fp in seen:
            rep.warn("Opérations", line, None, f"Ligne identique à la ligne {seen[fp]} : vérifie qu'il ne s'agit pas d'un doublon.")
        else:
            seen[fp] = line

    for _, r in t["credits"].iterrows():
        if types_by_id.get(r["id_compte"]) not in (None, "Crédit"):
            rep.warn("Crédits", int(r["_ligne"]), "id_compte", "Ce compte n'est pas de type Crédit.")

    for _, r in t["supports"].iterrows():
        if r["classe"] and r["classe"] not in CLASSES:
            rep.warn("Supports", int(r["_ligne"]), "classe", f"Classe « {r['classe']} » non prévue : rangée dans Autres.")
        if (r["cours_auto"] or "").lower() == "oui" and not r["ticker"]:
            rep.warn("Supports", int(r["_ligne"]), "ticker", "cours_auto = oui mais pas de ticker : cours non mis à jour.")

    alloc = t.get("allocation_cible")
    if alloc is not None and len(alloc):
        tot = pd.to_numeric(alloc["part_cible"], errors="coerce").fillna(0).sum()
        if abs(tot - 1) > 0.005:
            rep.warn("Allocation_cible", None, "part_cible", f"Les parts cibles font {tot * 100:.0f} % au lieu de 100 % : l'app les ramène à 100 %.")
