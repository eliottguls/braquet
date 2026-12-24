"""Pistes d'économies : où passent les dépenses qui reviennent, et ce que rapporterait un petit changement.

Chaque dépense compte dans une seule piste. Les achats exceptionnels et les vacances n'y sont pas :
les réduire ne ferait rien gagner l'année suivante.
"""
import re
import unicodedata

import pandas as pd

from . import recurrents

MOIS = 12
EXCEPTIONNEL = 150      # au-delà, un paiement seul n'est pas une habitude (sauf courses et carburant)
# livret A : taux officiel, à mettre à jour à chaque changement (1er février, 1er août)
LIVRET_A = {"taux": 1.7, "plafond": 22950, "depuis": "2026-08-01",
            "source": "https://www.info.gouv.fr/actualite/augmentation-du-taux-du-livret-a-a-compter-du-1er-aout-2026"}

HORS = r"vacances|voyage|sante|loyer|loger|logement|impot|taxe|assurance|epargne|revenus|salaire"
CANTINE = r"restaurant (?:d )?entre|restaurant (?:d )?entreprise|restaurant inter ?entreprises?|repas midi"      # le libellé est souvent coupé
CHARGE = r"loyer|loger|logement|energie|electricite|edf|engie|gaz|eau|assurance|mutuelle|credit|pret|impots?|taxe|pension"     # régulier, mais pas un choix
MOTS = {
    "repas": r"restaurant|resto|restau|brasserie|bistrot?|creperie|pizz|kebab|tacos|burger|sushi|grill|bouillon|snack|fast food|mc ?donald|kfc|bk|quick|subway|"
             r"starbucks|glovo|uber ?eats|deliveroo|just eat|cafe|bar|pub|taverne|cantine|boulangerie|cerveceria",
    "sorties": r"cine|cinema|cineland|pathe|ugc|kart|karting|circuit|bowling|laser|escape|concert|festival|billetterie|ticket|tickets|ticketing|weezevent|yurplan|"
               r"steam|playstation|nintendo|xbox|discotheque|musee|parc",
    "carburant": r"station|totalenergies|total|esso|shell|bp|avia|dac|repsol|cepsa",
    "courses": r"leclerc|super u|hyper u|u express|carrefour|carrefourmarket|intermarche|lidl|aldi|auchan|casino|monoprix|franprix|biocoop|picard|netto|mercadona",
    "sport": r"decathlon|intersport|go sport|klikego|cycles?|velo|privatesportshop|alltricks|probikeshop",
    "en_ligne": r"amazon|aliexpress|temu|shein|cdiscount|fnac|darty|boulanger|vinted|apple|zalando|ebay|paypal",
}
POSTES = {"courses": r"courses", "carburant": r"essence|carburant", "sport": r"velo|sport", "repas": r"repas|resto|restaurant"}
FOIS = {0: "Rien", 25: "1 sur 4", 50: "1 sur 2"}       # « en moins », choix affichés à l'écran
PART = {0: "Rien", 5: "5 %", 10: "10 %"}
THEMES = {  # nom, unité, idée, choix de départ, choix possibles (en % de moins)
    "repas": ("Restos, bars et livraison", "sorties", "Garde les bons moments et saute les repas pris par habitude.", 25, FOIS),
    "sorties": ("Sorties et jeux", "achats", "Choisis à l'avance les sorties qui comptent le plus pour toi.", 25, FOIS),
    "en_ligne": ("Achats en ligne et high-tech", "achats", "Attends 48 heures avant de valider : souvent, l'envie passe.", 25, FOIS),
    "carburant": ("Carburant", "pleins", "Compare avant le plein : les stations de supermarché sont souvent moins chères.", 5, PART),
    "courses": ("Courses", "passages", "Marques de distributeur, liste avant de partir, un gros passage plutôt que trois petits.", 0, PART),
    "sport": ("Sport et équipement", "achats", "L'occasion et les soldes suffisent souvent pour l'équipement.", 0, FOIS),
}


def plat(s) -> str:
    """Minuscules, sans accent ni ponctuation ; une case vide (None ou NaN) donne une chaîne vide."""
    s = unicodedata.normalize("NFD", s.lower() if isinstance(s, str) else "")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if not unicodedata.combining(c))).split())


def _trouve(motif: str, s: str) -> bool:
    return bool(re.search(rf"\b(?:{motif})\b", s))


def theme(libelle, categorie, poste, montant: float) -> str | None:
    """Piste d'une dépense ; « hors » si elle ne se réduit pas, None si on ne la reconnaît pas."""
    lib, cat, sub = plat(re.sub(r"(?i)^carte \d\d/\d\d ", "", str(libelle))), plat(categorie), plat(poste)
    if _trouve(HORS, f"{cat} {sub}"):
        return "hors"
    if _trouve(CANTINE, f"{lib} {sub}"):
        return "cantine"
    t = next((k for k, m in POSTES.items() if _trouve(m, sub)), None)
    if t is None:
        t = next((k for k, m in MOTS.items() if _trouve(m, lib)), None)
        if t is None and _trouve("relais", lib) and montant >= 30:      # stations d'autoroute et de ville
            t = "carburant"
        if t is None and _trouve("loisirs?", f"{cat} {sub}"):
            t = "sorties"
        if t in ("courses", "carburant") and _trouve("station|dac|carburant", lib):
            t = "carburant"
    if t is None:
        return "hors" if sub else None
    return "hors" if montant > EXCEPTIONNEL and t not in ("courses", "carburant") else t


def _options(choix: dict, par_an: float) -> list[dict]:
    return [{"choix": p, "nom": n, "gain": round(par_an * p / 100, 2)} for p, n in choix.items()]


def compute(df: pd.DataFrame, today: pd.Timestamp, series: list[dict], nom, projets: set[str] = frozenset(), especes: float = 0.0, livret_a: float = 0.0) -> dict:
    """`df` : opérations avec leur nature. `series` : opérations régulières. `nom` : libellé -> nom lisible. `projets` : postes suivis à part."""
    fin = today.to_period("M")
    complets = sorted(m for m in df["mois"].unique() if m < str(fin)) if len(df) else []
    # le premier mois relevé est rarement entier
    mois = [str(p) for p in pd.period_range(fin - MOIS, fin - 1, freq="M") if complets and str(p) > complets[0]]
    if len(mois) < 3:
        return {"vide": True}
    d = df[(df["nature"] == "depense") & df["mois"].isin(mois)].copy()
    par_an = 12 / len(mois)
    d["m"] = -d["montant"]
    d["cle"] = recurrents.keys(d) if len(d) else ""
    abos = [s for s in series if s["type"] == "abonnement" and not _trouve(CHARGE, plat(f"{s['nom']} {s['cle']} {s.get('categorie') or ''}"))]
    regulier = d["cle"].isin({s["cle"] for s in series})
    # un service d'abonnement qui n'est plus régulier est arrêté : plus rien à y gagner
    arrete = d["cle"].map(lambda k: any(k == s or k.startswith(s + " ") for s in recurrents.SERVICES if s not in recurrents.SHOPS)).astype(bool)
    reste = d[~regulier & ~arrete]
    reste = reste.assign(theme=[("hors" if r.sous_categorie in projets else theme(r.libelle, r.categorie, r.sous_categorie, r.m))
                                for r in reste.itertuples()], nom=[nom(x) for x in reste["libelle"]])
    moitie = len(mois) // 2
    avant, apres = mois[:moitie], mois[-moitie:]
    pistes = []
    for k, (titre, unite, idee, depart, choix) in THEMES.items():
        g = reste[reste["theme"] == k]
        total, nb = float(g["m"].sum()), len(g)
        if nb < 4 or total * par_an < 40:
            continue
        a, b = (float(g.loc[g["mois"].isin(x), "m"].sum()) / moitie for x in (avant, apres))
        qui = g.groupby("nom")["m"].agg(["count", "sum"]).sort_values("sum", ascending=False)
        pistes.append({"id": k, "nom": titre, "unite": unite, "idee": idee, "nb": nb, "total": round(total, 2), "par_mois": round(total / len(mois), 2),
                       "panier": round(total / nb, 2), "par_an": round(total * par_an, 2),
                       "avant": round(a, 2), "recent": round(b, 2), "hausse": bool(b > a * 1.25 and b - a >= 10),
                       "marchands": [{"nom": n, "nb": int(x["count"]), "total": round(float(x["sum"]), 2)} for n, x in qui.head(6).iterrows()],
                       "autres": max(0, len(qui) - 6), "options": _options(choix, total * par_an), "depart": depart})
    pistes.sort(key=lambda p: (-next(o["gain"] for o in p["options"] if o["choix"] == p["depart"]), -p["par_an"]))
    frais = lambda s: bool(re.search(r"\b(cotisation|frais|commission|tenue de compte)\b", plat(s["nom"] + " " + s["cle"])))  # noqa: E731
    abonnements = [{"id": s["cle"], "nom": s["nom"], "par_mois": s["par_mois"], "par_an": s["par_an"], "frais": frais(s), "depart": frais(s)} for s in abos]
    inconnu = reste[reste["theme"].isna()]
    total = float(d["m"].sum())
    return {"vide": False, "du": mois[0], "au": mois[-1], "mois": len(mois), "total": round(total, 2),
            "pistes": pistes, "abonnements": sorted(abonnements, key=lambda s: -s["par_an"]),
            "non_reconnu": {"nb": len(inconnu), "total": round(float(inconnu["m"].sum()), 2), "part": round(float(inconnu["m"].sum()) / total * 100) if total > 0 else 0},
            "especes": _especes(especes, total / len(mois), livret_a)}


def _especes(solde: float, depenses: float, livret_a: float = 0.0) -> dict | None:
    """Ce que rapporterait la place restante du livret A avec l'argent des comptes courants, en gardant deux mois de dépenses."""
    dort = solde - 2 * max(depenses, 0)
    if dort < 500:
        return None
    libre = max(0.0, min(dort, LIVRET_A["plafond"] - livret_a)) // 100 * 100
    return {"solde": round(solde, 2), "garde": round(solde - libre, 2), "dort": round(dort - libre, 2), "libre": libre, "gain": round(libre * LIVRET_A["taux"] / 100, 2), **LIVRET_A}
