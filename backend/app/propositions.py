"""Scénarios d'investissement construits à partir de la situation et des objectifs de l'utilisateur.

Trois profils appliquent les mêmes règles générales, toutes affichées à l'écran : réserve de sécurité, puis objectifs du plus
proche au plus lointain, part en actions selon les années restantes, puis choix du compte. Ce sont des simulations à comparer :
aucun profil n'est recommandé, aucun produit n'est nommé.
Calculs purs, sans base ni moteur : `engine.propositions` prépare les données.
"""
from __future__ import annotations

import re
from functools import lru_cache

import numpy as np

A_JOUR = "2026-12-24"
SP = "https://www.service-public.gouv.fr/particuliers/vosdroits/"
AOUT = "https://www.moneyvox.fr/livret-a/actualites/109680/livret-a-lep-voici-les-nouveaux-taux-officiels-de-vos-livrets-epargne-au-1er-aout-2026"
FISCAL = "https://www.previssima.fr/actualite/assurance-vie-pea-scpi-quelles-sont-les-regles-fiscales-de-vos-differents-placements-cette-annee.html"
PEL = "https://www.moneyvox.fr/placement/PEL_plan-epargne-logement.php"
FE = "https://placement.meilleurtaux.com/assurance-vie/actualites/2026-juillet/fonds-euros-confirment-stabilite-taux-moyen-2-63.html"
MSCI = "https://www.msci.com/documents/10199/8e74bd60-019e-4ef5-8181-49c32ea67d57"
JUST = "https://www.justetf.com/uk/asset-comparisons/index-comparisons/msci-world-vs-msci-em"
PEA_ETF = "https://finance-heros.fr/etf-pea/"
OR = "https://www.jechange.fr/banques/news/vendre-or-herite-sans-facture-taxe-11-5-pourcent-prix-de-vente-fisc"
ASPIM = "https://www.aspim.fr/content/uploads/2026/02/ASPIM_CP-4T-2025_V4.pdf"

# livrets : taux en % par an, plafond de versement
LIVRETS = {"LEP": (2.5, 10000), "Livret Jeune": (1.7, 1600), "Livret A": (1.7, 22950), "LDDS": (1.7, 12000)}
PEA_PLAFOND, PEA_RATTACHE = 150000, 20000

# rendement par an après frais courants, et amplitude habituelle ; hypothèses prudentes, montrées à l'écran
HYPOTHESES = {"actions": (5.0, 15.0), "obligations": (2.5, 5.0), "or": (2.0, 15.0), "scpi": (3.0, 8.0), "crypto": (5.0, 60.0), "paris": (5.0, 25.0), "fonds_euros": (2.15, 0.0)}
RISQUES = ("actions", "obligations", "or", "scpi", "crypto", "paris")
CORRELATION = np.array([[1, .2, .1, .4, .4, .85], [.2, 1, .2, .2, 0, .15], [.1, .2, 1, 0, .1, .1], [.4, .2, 0, 1, .1, .35], [.4, 0, .1, .1, 1, .4], [.85, .15, .1, .35, .4, 1]])
CHUTE = {"actions": .40, "obligations": .10, "or": .20, "scpi": .20, "crypto": .80, "paris": .60}       # mauvaise période testée
NOMS = {"livrets": "Livrets", "courant": "Compte courant", "fonds_euros": "Fonds euros", "obligations": "Obligations", "actions": "Actions",
        "or": "Or", "scpi": "Immobilier (SCPI)", "crypto": "Cryptomonnaies", "paris": "Paris ciblés"}

# part en actions selon les années restantes : (années, %), droites entre les points
PROFILS = {
    "prudent": {"nom": "Prudent", "texte": "Les objectifs datés d'abord, peu de Bourse.", "actions": ((5, 0), (10, 25), (20, 50)), "obligations": 0.0},
    "equilibre": {"nom": "Équilibré", "texte": "De la Bourse seulement quand il reste du temps.", "actions": ((3, 0), (8, 40), (15, 70)), "obligations": 0.5},
    "dynamique": {"nom": "Dynamique", "texte": "Plus de Bourse, donc de plus grosses baisses possibles.", "actions": ((3, 0), (8, 60), (15, 90)), "obligations": 0.5},
}
INFLATION = 0.02
OPTIONS = {"or": (5, 8), "scpi": (10, 10), "paris": (10, 10), "crypto": (2, 10)}      # part en % quand l'option est choisie, années minimum
SITUATION = {"rattache": False, "lep": False, "tranche": 11, "mois_securite": 3, "or": False, "or_physique": False, "scpi": False, "paris": False, "crypto": False}
# recettes citées dans des vidéos ou des livres d'investissement, appliquées à l'argent le plus long ; parts en %
RECETTES = [
    {"nom": "100 % actions monde", "origine": "Le point de comparaison", "poids": {"actions": 100}},
    {"nom": "90 / 10", "origine": "Modèle Vanguard pour les jeunes épargnants", "poids": {"actions": 90, "obligations": 10}},
    {"nom": "80 / 20", "origine": "Offensif et équilibre, horizon 25 ans", "poids": {"actions": 70, "paris": 10, "fonds_euros": 20}},
    {"nom": "Malkiel, avant 35 ans", "origine": "Burton Malkiel, économiste", "poids": {"actions": 70, "obligations": 15, "scpi": 10, "livrets": 5}},
    {"nom": "Multi-actifs", "origine": "Actions, or, fonds euros et un peu de crypto", "poids": {"actions": 60, "paris": 10, "or": 10, "fonds_euros": 15, "crypto": 5}},
    {"nom": "Cinq paniers", "origine": "Livret, fonds euros, ETF, SCPI et or", "poids": {"actions": 60, "scpi": 15, "livrets": 10, "fonds_euros": 10, "or": 5}},
    {"nom": "Le marché mondial", "origine": "Tout ce qui s'échange dans le monde", "poids": {"actions": 57, "obligations": 38, "or": 4.5, "crypto": .5}},
    {"nom": "Portefeuille permanent", "origine": "Harry Browne : quatre quarts", "poids": {"actions": 25, "obligations": 50, "or": 25}},
]
LOGEMENT = re.compile(r"maison|appart|logement|immobilier|r[ée]sidence|achat immo", re.I)
SCENARIOS = 1000


def part_actions(profil: str, annees) -> np.ndarray:
    x, y = zip(*PROFILS[profil]["actions"])
    return np.interp(annees, x, y) / 100


def _parts(profil: str, annees: float, sit: dict) -> dict:
    """Répartition voulue d'une poche à n années de sa date ; « sur » regroupe livrets, fonds euros et obligations."""
    plus = {k: p / 100 for k, (p, mini) in OPTIONS.items() if sit.get(k) and annees >= mini}
    base = 1 - sum(plus.values())
    a = float(part_actions(profil, annees))
    return {"actions": a * base, "sur": (1 - a) * base, **plus}


@lru_cache(maxsize=2)
def _chocs(mois: int, seed: int = 7) -> np.ndarray:
    z = np.random.default_rng(seed).standard_normal((mois, SCENARIOS, len(RISQUES)))
    return (z @ np.linalg.cholesky(CORRELATION).T).astype(np.float32)


def _avancer(debut: float, versement: float, mois: int, poids, taux_sur: float, cible: float | None, hyp: dict) -> dict:
    """Montants possibles après n mois. `poids(mois restants)` donne la part de chaque actif risqué, rééquilibrée chaque mois."""
    chocs = _chocs(600)[:mois]
    mu = np.array([np.log(1 + hyp[k][0] / 100) / 12 for k in RISQUES])
    s = np.array([hyp[k][1] / 100 / np.sqrt(12) for k in RISQUES])
    g = np.exp(mu - s * s / 2 + s * chocs) - 1
    sur = (1 + taux_sur / 100) ** (1 / 12) - 1
    a, b = np.ones(SCENARIOS), np.zeros(SCENARIOS)          # ce que devient 1 € déjà là, et 1 € versé chaque mois
    for i in range(mois):
        x = poids(mois - i)
        k = 1 + g[i] @ x + (1 - x.sum()) * sur
        a, b = a * k, b * k + 1
    w = debut * a + versement * b
    p10, p50, p90 = (round(float(x), 2) for x in np.percentile(w, [10, 50, 90]))
    return {"p10": p10, "p50": p50, "p90": p90, "verse": round(debut + versement * mois, 2),
            "aujourdhui": round(p50 / (1 + INFLATION) ** (mois / 12), 2),
            "chance": round(float(np.mean(w >= cible - 0.5)) * 100) if cible else None,
            # versement qui atteint le montant dans 8 simulations sur 10
            "besoin": round(max(0.0, float(np.percentile((cible - debut * a) / b, 80))), 2) if cible and mois else 0.0}


def simuler(profil: str, sit: dict, debut: float, versement: float, mois: int, taux_sur: float, oblig: float, cible: float | None, hyp: dict) -> dict:
    """Une poche selon un profil : la part en actions baisse toute seule à l'approche de la date. `oblig` : part des obligations dans le sûr."""
    def poids(reste):
        p = _parts(profil, reste / 12, sit)
        return np.array([p["actions"], p["sur"] * oblig, p.get("or", 0), p.get("scpi", 0), p.get("crypto", 0), p.get("paris", 0)])
    return _avancer(debut, versement, mois, poids, taux_sur, cible, hyp)


def recettes(poche: dict, hyp: dict) -> list[dict]:
    """Les répartitions connues, avec le même départ et les mêmes versements que la poche la plus longue."""
    out = []
    for m in RECETTES:
        w = {k: v / 100 for k, v in m["poids"].items()}
        x = np.array([w.get(k, 0.0) for k in RISQUES])
        sur = w.get("livrets", 0) + w.get("fonds_euros", 0)
        taux = (w.get("livrets", 0) * LIVRETS["Livret A"][0] + w.get("fonds_euros", 0) * hyp["fonds_euros"][0]) / sur if sur else 0.0
        r = _avancer(poche["depart"], poche["versement"], min(poche["mois"], 600), lambda _, x=x: x, taux, poche["cible"], hyp)
        out.append({"nom": m["nom"], "origine": m["origine"], "parts": [{"id": k, "nom": NOMS[k], "part": v} for k, v in m["poids"].items()],
                    "mauvais": round(r["p10"] / (1 + INFLATION) ** (poche["mois"] / 12), 2), "chute": round(sum(w.get(k, 0) * c for k, c in CHUTE.items()) * 100), **r})
    return out


def _moyen(profil: str, sit: dict, mois: int, taux_sur: float, oblig: float, hyp: dict) -> float:
    """Rendement moyen attendu d'ici la date, en % par an."""
    t = []
    for m in range(mois, 0, -max(1, mois // 24)):
        p = _parts(profil, m / 12, sit)
        t.append(sum(p.get(k, 0) * hyp[k][0] for k in ("actions", "or", "scpi", "crypto", "paris")) + p["sur"] * (oblig * hyp["obligations"][0] + (1 - oblig) * taux_sur))
    return float(np.mean(t)) if t else 0.0


def _livrets(comptes: dict, sit: dict) -> list[dict]:
    """Place de chaque livret permis, dans l'ordre d'utilisation : le mieux payé, puis ceux déjà ouverts."""
    out = []
    for t, (taux, plafond) in LIVRETS.items():
        a = comptes.get(t, 0.0)
        permis = {"LEP": sit["lep"], "LDDS": not sit["rattache"], "Livret Jeune": False}.get(t, True)
        place = max(a, plafond) if permis else a
        if place > 0:
            out.append({"type": t, "taux": taux, "place": place, "actuel": a})
    return out


def _compte(classe: str, sit: dict, pea_place: float) -> str:
    """Compte des options : le PEA n'accepte ni or, ni SCPI, ni cryptomonnaies."""
    return {"crypto": "Compte crypto", "or": "Pièces ou lingots" if sit["or_physique"] else "Assurance-vie",
            "paris": "PEA" if pea_place > 0 else "Assurance-vie"}.get(classe, "Assurance-vie")


def scenario(profil: str, d: dict, sit: dict, hyp: dict) -> dict:
    """Un profil appliqué : où va l'argent déjà là, où va celui de chaque mois, et ce que cela peut donner."""
    comptes = d["comptes"]
    livrets = _livrets(comptes, sit)
    liquide = comptes.get("Compte courant", 0.0) + sum(comptes.get(t, 0.0) for t in LIVRETS)
    libre = reste = max(0.0, liquide)
    dep, prets = max(0.0, d["depenses"]), []

    def prendre(montant):
        nonlocal reste
        x = min(max(0.0, montant), reste)
        reste -= x
        return x

    secu_voulu = dep * sit["mois_securite"]
    secu = prendre(secu_voulu)
    courant = min(secu, dep)                      # un mois de dépenses reste sur le compte courant
    prets.append({"id": "securite", "nom": "Sécurité", "sur": secu - courant, "annees": 0})
    if d["proches"] > 0:
        prets.append({"id": "proches", "nom": "Projets en cours", "sur": prendre(d["proches"]), "annees": 0})

    # objectifs : du plus proche au plus lointain, ceux sans date ou à date fixe en dernier
    ordre = sorted(d["poches"], key=lambda p: (p["ferme"] or p["mois"] is None or not p["cible"], p["mois"] or 9999))
    long = next((p for p in reversed(ordre) if p["ferme"]), next((p for p in reversed(ordre) if not p.get("tous_les")), ordre[-1] if ordre else None))
    lignes = []
    for p in ordre:
        ob = PROFILS[profil]["obligations"] if (p["mois"] or 240) >= 36 else 0.0
        deja = p["bourse"] + p["ailleurs"]
        mois = p["mois"] if p["mois"] is not None else 240
        taux = _moyen(profil, sit, mois, hyp["fonds_euros"][0], ob, hyp)
        if p is long:
            x = 0.0                               # reçoit le reste, à la fin
        elif p.get("tous_les"):                   # dépense qui revient : préparée mois après mois, pas prise sur l'argent des autres objectifs
            x = prendre((p["cible"] or 0) * max(0.0, 1 - mois / p["tous_les"]) - deja)
        else:                                     # assez pour atteindre le montant sans nouveau versement
            x = prendre((p["cible"] or 0) / (1 + taux / 100) ** (mois / 12) - deja) if mois >= 36 else prendre((p["cible"] or 0) - deja)
        lignes.append({"p": p, "x": x, "mois": mois, "ob": ob, "taux": taux})
    if long is not None:
        next(q for q in lignes if q["p"] is long)["x"] = prendre(reste)

    # chaque mois : le nécessaire pour chaque objectif, du plus proche au plus lointain, puis le reste au plus long
    capacite = max(0.0, d["capacite"])
    dispo = capacite
    for q in lignes:
        p = q["p"]
        avant = q["x"] + p["bourse"] + p["ailleurs"]
        need = (simuler(profil, sit, avant, 0.0, min(q["mois"], 600), LIVRETS["Livret A"][0], q["ob"], p["cible"], hyp)["besoin"] if q["mois"] >= 36
                else max(0.0, p["cible"] - avant) / max(1, q["mois"])) if p["cible"] and p is not long else 0.0
        q["v"] = 0.0 if p is long else min(dispo, need)
        q["need"] = need
        dispo -= q["v"]
    if long is not None:
        next(q for q in lignes if q["p"] is long)["v"] = dispo

    # classes d'actifs et comptes
    pea_place = max(0.0, (PEA_RATTACHE if sit["rattache"] else PEA_PLAFOND) - d["pea_verse"])
    vers, classes, chaque = {}, {"courant": courant, "actions": d["bourse"]}, {}

    def ajoute(dico, compte, classe, montant):
        if montant > 0.005:
            dico[(compte, classe)] = dico.get((compte, classe), 0.0) + montant

    def au_livret(montant):
        for lv in livrets:
            x = min(montant, lv["place"])
            if x > 0:
                lv["place"] -= x
                ajoute(vers, lv["type"], "livrets", x)
                classes["livrets"] = classes.get("livrets", 0.0) + x
                montant -= x
        return montant

    def met(classe, compte, montant):
        ajoute(vers, compte, classe, montant)
        classes[classe] = classes.get(classe, 0.0) + max(0.0, montant)

    ajoute(vers, "Compte courant", "courant", courant)
    for s in prets:
        met("courant", "Compte courant", au_livret(s["sur"]))
    poches = []
    for q in lignes:
        p, ans = q["p"], q["mois"] / 12
        parts = _parts(profil, ans, sit)
        total = q["x"] + p["bourse"] + p["ailleurs"]
        retraite = p["ferme"] and ans >= 15
        # argent déjà là : on complète les actions sans rien vendre
        x_actions = min(q["x"], max(0.0, parts["actions"] * (q["x"] + p["bourse"]) - p["bourse"]))
        compte = "PER" if retraite and sit["tranche"] >= 30 else "PEA"
        dans = min(x_actions, pea_place) if compte == "PEA" else x_actions
        if compte == "PEA":
            pea_place -= dans
        met("actions", compte, dans)
        met("actions", "Assurance-vie", x_actions - dans)
        autres = {k: min(q["x"] - x_actions, parts.get(k, 0) * q["x"]) for k in OPTIONS}
        for k, v in autres.items():
            met(k, _compte(k, sit, pea_place), v)
            if _compte(k, sit, pea_place) == "PEA":
                pea_place = max(0.0, pea_place - v)
        sur = max(0.0, q["x"] - x_actions - sum(autres.values()))
        deborde = au_livret(sur)
        if ans < 2:
            met("courant", "Compte courant", deborde)
        else:
            met("obligations", "Assurance-vie", deborde * q["ob"])
            met("fonds_euros", "Assurance-vie", deborde * (1 - q["ob"]))
        va = q["v"] * parts["actions"]            # chaque versement suit la répartition voulue
        ajoute(chaque, compte if pea_place > 0 or compte == "PER" else "Assurance-vie", "actions", va)
        for k in OPTIONS:
            ajoute(chaque, _compte(k, sit, pea_place), k, min(q["v"] - va, parts.get(k, 0) * q["v"]))
        rs = q["v"] - va - sum(min(q["v"] - va, parts.get(k, 0) * q["v"]) for k in OPTIONS)
        place = sum(lv["place"] for lv in livrets)
        if place >= rs * 6:                       # au moins six mois de place sur les livrets
            ajoute(chaque, next((lv["type"] for lv in livrets if lv["place"] > 0), "Livret A"), "livrets", rs)
        elif ans < 2:
            ajoute(chaque, "Compte courant", "courant", rs)
        else:
            ajoute(chaque, "Assurance-vie", "obligations", rs * q["ob"])
            ajoute(chaque, "Assurance-vie", "fonds_euros", rs * (1 - q["ob"]))
        au_livrets = (sur - deborde) / sur if sur > 0 else 0.0
        taux_sur = au_livrets * LIVRETS["Livret A"][0] + (1 - au_livrets) * (hyp["fonds_euros"][0] if ans >= 2 else 0.0)
        ob = q["ob"] * (1 - au_livrets)
        sim = simuler(profil, sit, total, q["v"], min(q["mois"], 600), taux_sur, ob, p["cible"], hyp) if q["mois"] else None
        fait = bool(p["cible"] and total >= p["cible"] - 0.5)
        poches.append({"id": p["id"], "nom": p["nom"], "date": p["date"], "mois": p["mois"], "cible": p["cible"], "tous_les": p.get("tous_les"), "couleur": p.get("couleur"), "deja": round(p["bourse"] + p["ailleurs"], 2),
                       "ajout": round(q["x"], 2), "depart": round(total, 2), "versement": round(q["v"], 2), "part_actions": round(parts["actions"] * 100),
                       "besoin": round(q["need"], 2), "manque": round(max(0.0, q["need"] - q["v"]), 2) if p is not long else 0.0, "fait": fait, "resultat": sim, "pourquoi": _pourquoi(p, ans, parts, profil)})

    ordre_c = ["courant", "livrets", "fonds_euros", "obligations", "actions", "paris", "scpi", "or", "crypto"]
    tot = sum(classes.values())
    perte = sum(classes.get(k, 0) * v for k, v in CHUTE.items())
    liste = lambda dico: [{"compte": c, "classe": k, "nom": NOMS[k], "montant": round(v, 2)} for (c, k), v in sorted(dico.items(), key=lambda x: (ordre_c.index(x[0][1]), -x[1]))]  # noqa: E731
    cibles = {}
    for (c, _), v in vers.items():
        cibles[c] = cibles.get(c, 0.0) + v
    mouvements = []
    for c in dict.fromkeys(["Compte courant", *LIVRETS, *cibles]):
        actuel = comptes.get(c, 0.0) if c == "Compte courant" or c in LIVRETS else 0.0
        e = cibles.get(c, 0.0) - actuel
        if abs(e) >= 1:
            mouvements.append({"compte": c, "montant": round(e, 2)})
    return {"id": profil, "nom": PROFILS[profil]["nom"], "texte": PROFILS[profil]["texte"], "securite": {"montant": round(secu, 2), "voulu": round(secu_voulu, 2)},
            "proches": round(d["proches"], 2), "poches": poches, "classes": [{"id": k, "nom": NOMS[k], "montant": round(classes[k], 2), "part": round(classes[k] / tot * 100) if tot else 0} for k in ordre_c if classes.get(k, 0) > 0.5],
            "total": round(tot, 2), "a_placer": round(libre, 2), "maintenant": liste(vers), "mouvements": sorted(mouvements, key=lambda m: m["montant"]),
            "chaque_mois": liste(chaque), "capacite": round(capacite, 2), "perte": round(perte, 2),
            "pea_mois": int(pea_place // sum(v for (c, _), v in chaque.items() if c == "PEA")) if sum(v for (c, _), v in chaque.items() if c == "PEA") > 0 else None}


def _pourquoi(p: dict, ans: float, parts: dict, profil: str) -> str:
    if p["mois"] is None:
        return "Sans date, cette poche est comptée sur 20 ans."
    if ans < 3:
        return "Moins de 3 ans : pas de Bourse, une baisse n'aurait pas le temps de se rattraper."
    if parts["actions"] < 0.005:
        return f"{int(ans + 0.5)} ans, c'est encore court pour ce profil : pas de Bourse."
    if ans < 15:
        return f"{int(ans + 0.5)} ans : une part en Bourse, qui baisse chaque année jusqu'à zéro à l'approche de la date."
    return f"{int(ans + 0.5)} ans : c'est l'argent qui a le plus de temps pour traverser les baisses."


def catalogue(d: dict, sit: dict, scenarios: list[dict]) -> list[dict]:
    """Chaque placement passé en revue : utilisé ou non, et pourquoi. statut : oui, option, non, ferme."""
    comptes = d["comptes"]
    sert = {(m["compte"], m["classe"]) for s in scenarios for m in s["maintenant"] + s["chaque_mois"]}
    par_compte, par_classe = {c for c, _ in sert}, {k for _, k in sert}
    maison = any(LOGEMENT.search(p["nom"] or "") for p in d["poches"])
    pea_max = PEA_RATTACHE if sit["rattache"] else PEA_PLAFOND
    e = lambda v: f"{v:,.0f} €".replace(",", "\u202f")  # noqa: E731
    livret_net, pel_net = LIVRETS["Livret A"][0], 2.0 * 0.70
    out = []

    def ajoute(groupe, nom, statut, texte, repere, source=None):
        fine = lambda t: re.sub(r"(?<=\d) (?=\d{3}\b|[%€])", "\u202f", t)      # espaces insécables dans les nombres  # noqa: E731
        out.append({"groupe": groupe, "nom": nom, "statut": statut, "texte": fine(texte), "repere": fine(repere), "source": source})
    opt = lambda k: "oui" if sit[k] else "option"  # noqa: E731

    g = "Livrets et épargne logement"
    a = comptes.get("Livret A", 0.0)
    ajoute(g, "Livret A", "oui", f"Garanti, sans impôt, disponible tout de suite. {'Le tien est plein.' if a >= 22950 else f'Il te reste {e(22950 - a)} de place.'}", "1,7 % net, 22 950 €", AOUT)
    ajoute(g, "LDDS", "ferme" if sit["rattache"] else "oui", "Fermé tant que tu es rattaché aux impôts de tes parents. Ouvert dès que tu fais ta propre déclaration." if sit["rattache"] else "Même taux que le livret A : il prend le relais quand le livret A est plein.", "1,7 % net, 12 000 €", SP + "F2368")
    ajoute(g, "LEP", "oui" if sit["lep"] else "ferme", "Le mieux payé des livrets : il passe en premier." if sit["lep"] else "Réservé aux revenus sous un plafond : 23 028 € de revenu fiscal pour une personne seule en 2026. Si tu y as droit, active-le dans Ma situation.", "2,5 % net, 10 000 €", "https://selectra.info/finance/actualites/marche/lep-eligibles-2026-plafonds-revenus-taux")
    j = comptes.get("Livret Jeune", 0.0)
    ajoute(g, "Livret jeune", "oui" if j else "non", ("Gardé tel quel. " + ("Il dépasse le plafond : plus de versement possible. " if j >= 1600 else "") if j else "") + "Il se ferme tout seul l'année de tes 25 ans.", "1,7 % net au moins, 1 600 €", "https://www.justice.fr/fiche/livret-jeune")
    ajoute(g, "PEL", "non", f"Après impôt, il rapporte environ {pel_net:.1f} % contre {livret_net:.1f} % pour le livret A, et l'argent est bloqué 4 ans. ".replace(".", ",", 2).replace("4 ans, ", "4 ans. ")
           + ("Son seul atout est un prêt à 3,2 % pour ton achat, si les banques prêtent plus cher ce jour-là." if maison else "Il sert surtout à préparer un achat immobilier."), "2 % brut si ouvert en 2026, 61 200 €", PEL)
    ajoute(g, "CEL", "non", "Moins bien payé que le livret A, et imposé.", "1,25 % brut", AOUT)
    ajoute(g, "Livret bancaire, compte à terme", "non", "Imposé à 31,4 %. À regarder seulement pour un projet court quand tes livrets sont pleins.", "Taux libre")

    g = "Comptes pour investir"
    ajoute(g, "PEA", "oui" if "PEA" in par_compte or d["bourse"] else "non", f"Le compte le moins imposé pour la Bourse après 5 ans. Il te reste {e(max(0, pea_max - d['pea_verse']))} à y verser" + (" : le plafond est de 20 000 € tant que tu es rattaché à tes parents." if sit["rattache"] else "."), f"18,6 % sur les gains après 5 ans, {e(pea_max)}", SP + "F2385")
    ajoute(g, "Assurance-vie", "oui" if "Assurance-vie" in par_compte else "option", "Disponible à tout moment. Elle accueille ce qui ne tient plus sur les livrets et ce que le PEA refuse : fonds euros, obligations, or. L'ouvrir tôt lance le délai de 8 ans.", "30 % sur les gains avant 8 ans ; ensuite 17,2 %, et 7,5 % au-delà de 4 600 € de gains par an", FISCAL)
    ajoute(g, "PER", "oui" if "PER" in par_compte else "non", f"Il réduit ton impôt à l'entrée, mais bloque l'argent jusqu'à la retraite, sauf achat de ta résidence principale. Utile surtout à partir de la tranche à 30 % ; la tienne est réglée sur {sit['tranche']} %.", "Impôt à la sortie", "https://www.service-public.gouv.fr/particuliers/actualites/A18841")
    prime = d["prime"]
    ajoute(g, "PEE, épargne salariale", "option" if prime or d["salariale"] else "non", (f"Placer ta prime ({e(prime)}) au lieu de la toucher t'évite environ {e(prime * sit['tranche'] / 100)} d'impôt. " if prime and sit["tranche"] else "") + "Bloqué 5 ans, sauf cas prévus comme l'achat de ta résidence principale. Vérifie si ton employeur complète tes versements.", "18,6 % sur les gains", SP + "F2142")
    ajoute(g, "PERCOL, PER d'entreprise", "option" if d["salariale"] else "non", "Intéressant quand l'employeur ajoute de l'argent (abondement). Bloqué jusqu'à la retraite, sauf achat de ta résidence principale.", "Selon ton accord d'entreprise", SP + "F36526")
    ajoute(g, "Compte-titres", "non", "Sans plafond, mais le plus imposé. Utile seulement quand le PEA est plein ou pour des titres qu'il refuse.", "31,4 % sur les gains", FISCAL)

    ajoute(g, "Assurance-vie au Luxembourg", "non", "Même impôt qu'en France, plus de protection si l'assureur fait faillite, mais des frais et un ticket d'entrée élevés. Conçue pour les gros patrimoines.", "Souvent 20 000 € ou plus à l'entrée")

    g = "Indices en Bourse"
    ajoute(g, "Monde entier (ACWI, All-World)", "oui", "Pays développés et émergents, environ 2 400 entreprises pour l'ACWI. Le plus large des indices : c'est la base des scénarios, sans pari.", "5 % par an supposés ; -56 % entre 2000 et 2003", MSCI)
    ajoute(g, "MSCI World", "oui", "Pays développés seulement, environ 1 250 grandes entreprises, surtout américaines. Le plus facile à trouver dans un PEA.", "-18 % au pire des 5 dernières années", JUST)
    ajoute(g, "S&P 500", "option", "500 grandes entreprises américaines. Un seul pays et beaucoup de technologie : déjà la plus grosse part d'un ETF monde.", "Compte comme un pari si tu l'ajoutes au monde", PEA_ETF)
    ajoute(g, "Nasdaq 100", opt("paris"), "Une centaine d'entreprises, surtout de la technologie. Il a perdu environ 80 % de 2000 à 2002. À garder dans les paris ciblés.", "Existe dans un PEA", PEA_ETF)
    ajoute(g, "Pays émergents", opt("paris"), "Inde, Chine, Taïwan, Brésil. Environ 1 160 entreprises. Déjà dans un indice monde entier, absents du MSCI World.", "-22 % au pire des 5 dernières années", JUST)
    ajoute(g, "Un seul pays (Chine, Inde, Japon)", opt("paris"), "Tout dépend d'une économie et d'un gouvernement. La Chine pèse environ 3 % du marché mondial : au-delà, c'est un pari.", "Frais plus élevés, jusqu'à 0,85 % par an", PEA_ETF)
    ajoute(g, "Petites entreprises", opt("paris"), "Elles bougent plus que les grandes et complètent un MSCI World, qui les ignore.", "Existe dans un PEA", PEA_ETF)
    ajoute(g, "Europe, CAC 40", opt("paris"), "Moins de technologie, pas de risque de change pour la zone euro. Déjà présente dans un ETF monde.", "Frais bas, dès 0,15 % par an", PEA_ETF)
    ajoute(g, "Secteurs, momentum, value", opt("paris"), "Un thème (santé, énergie, IA) ou une règle de tri. Ils peuvent battre l'indice pendant des années, puis faire l'inverse.", "Rares dans un PEA")
    ajoute(g, "Actions à dividendes", "non", "Un dividende n'est pas un gain en plus : le cours baisse d'autant. Pour faire grandir une épargne, un fonds qui réinvestit est plus simple.", "Utile surtout pour toucher un revenu")
    ajoute(g, "ETF à effet de levier", "non", "Ils doublent les hausses et les baisses de chaque jour. Après une forte chute, ils peuvent ne jamais s'en remettre.", "Non simulé")

    g = "Or et matières premières"
    ajoute(g, "Or physique : pièces et lingots", "oui" if sit["or"] and sit["or_physique"] else "option", "À toi, sans intermédiaire. Mais tu payes une prime à l'achat (3,7 à 5,6 % sur un Napoléon par exemple), tu dois le stocker, et tu ne peux pas en vendre un morceau. Garde la facture : sans elle, l'impôt porte sur tout le prix de vente.", "11,5 % du prix, ou 36,2 % du gain, nul après 22 ans", OR)
    ajoute(g, "Or en Bourse (ETC)", "oui" if sit["or"] and not sit["or_physique"] else "option", "Un titre garanti par de l'or en coffre. Facile à acheter par petites sommes et à revendre, dans une assurance-vie ou un compte-titres, jamais dans un PEA.", "2 % par an supposés, sans revenu")
    ajoute(g, "Mines d'or", "non", "Ce sont des actions, pas de l'or : elles amplifient ses hausses et ses baisses.", "1,5 à 2,5 fois les mouvements de l'or")
    ajoute(g, "Argent, pétrole, autres matières premières", "non", "Pas de revenu, prix très variables, et les fonds perdent souvent à renouveler leurs contrats.", "Non simulé")

    g = "Obligations et placements sûrs"
    ajoute(g, "Fonds euros", "oui" if "fonds_euros" in par_classe else "option", "Capital garanti par l'assureur, dans une assurance-vie. Il prend le relais des livrets pleins, pour des projets à 2 ans ou plus.", "2,63 % en moyenne en 2025, avant prélèvements sociaux", FE)
    ajoute(g, "Obligations à échéance", "oui" if "obligations" in par_classe else "option", "Un fonds qui se termine l'année de ton projet : tu connais à peu près le résultat si tu le gardes jusqu'au bout et si personne ne fait défaut.", "2,5 % par an supposés après frais")
    ajoute(g, "Obligations d'États et d'entreprises", "option", "Leur prix baisse quand les taux montent : jusqu'à -15 % en 2022 pour les plus longues.", "Durée du fonds plus courte que ton projet")
    ajoute(g, "Obligations à haut rendement", "non", "Prêts à des entreprises fragiles : elles chutent en même temps que la Bourse, environ -20 % en mars 2020.", "Non simulé")
    ajoute(g, "Fonds monétaires", "option", "Très stables, ils suivent le taux de la Banque centrale. Utiles dans un PEE avant de sortir l'argent, moins qu'un livret A ailleurs.", "Imposés selon le compte")

    g = "Immobilier"
    ajoute(g, "SCPI", opt("scpi"), "Immobilier loué par une société. Frais d'entrée élevés et revente lente : seulement pour 10 ans ou plus. En 2025, la baisse des parts a mangé une grande partie des loyers.", "4,91 % versés, mais +1,46 % au total en 2025", ASPIM)
    ajoute(g, "Foncières cotées", "option", "De l'immobilier acheté en Bourse : facile à revendre, mais aussi agité que les actions.", "Déjà un peu présentes dans un ETF monde")
    ajoute(g, "Achat pour louer", "non", "Un vrai travail, à crédit. Il réduit ce que tu peux emprunter pour ta résidence principale." if maison else "Un vrai travail, à crédit, avec des risques de loyers impayés.", "Non simulé")

    g = "Plus risqué"
    ajoute(g, "Actions en direct", "non", "Une seule entreprise peut perdre presque toute sa valeur. Même compte et même impôt que les ETF, avec plus de risque et de suivi.", "Non simulé")
    ajoute(g, "Cryptomonnaies", opt("crypto"), "Très variables : une perte de 80 % s'est déjà vue. À limiter à ce que tu peux perdre entièrement.", "31,4 % sur les gains")
    ajoute(g, "Dette privée, private equity", "non", "Argent bloqué des années et résultat difficile à vérifier. Accessible par certaines assurances-vie, avec des frais élevés.", "Non simulé")
    ajoute(g, "Produits structurés", "non", "Le gain et la protection dépendent de conditions compliquées, et la banque qui les vend se rémunère dedans.", "Non simulé")
    ajoute(g, "Prêts participatifs", "non", "Tu prêtes à un projet : s'il échoue, tu peux tout perdre.", "Non simulé")
    ajoute(g, "Comptes en devises, francs suisses", "non", "Un pari sur une monnaie, presque sans intérêts. Un compte à l'étranger se déclare chaque année aux impôts.", "Non simulé")
    return out


def reprendre(projets: list[dict], s: dict) -> list[dict]:
    """Recopie un scénario choisi dans les poches : argent réservé, versement et part en Bourse. Montants visés et dates ne bougent pas."""
    voulu, out = {p["id"]: p for p in s["poches"]}, []
    for x in projets:
        p = voulu.get(x["id"])
        if p:
            ans = (p["mois"] or 0) / 12
            x = {**x, "versement": p["versement"], "bourse": float(p["part_actions"]), "securiser": float(min(10, round(ans)))}
            if not x.get("comptes"):
                x["reserve"] = p["ajout"]
        out.append(x)
    return out


def calculer(d: dict, situation: dict | None) -> dict:
    sit = {**SITUATION, **{k: v for k, v in (situation or {}).items() if k in SITUATION}}
    hyp = {**HYPOTHESES, "actions": (d["rendement"], d["volatilite"])}
    if not d["poches"]:
        return {"vide": True, "situation": sit}
    sc = [scenario(p, d, sit, hyp) for p in PROFILS]
    longue = max((p for p in sc[1]["poches"] if p["mois"]), key=lambda p: p["mois"], default=None)
    return {"vide": False, "situation": sit, "regle": bool(situation), "scenarios": sc,
            "recettes": {"poche": longue["nom"], "annees": round(longue["mois"] / 12), "depart": longue["depart"], "versement": longue["versement"], "liste": recettes(longue, hyp)} if longue and longue["mois"] >= 120 else None, "catalogue": catalogue(d, sit, sc), "a_jour": A_JOUR,
            "options": {k: {"part": p, "annees": a, "nom": NOMS[k]} for k, (p, a) in OPTIONS.items()},
            "profils": {k: [{"annees": x, "part": y} for x, y in v["actions"]] for k, v in PROFILS.items()},
            "depenses": round(d["depenses"], 2), "chutes": [{"nom": NOMS[k], "part": round(v * 100)} for k, v in CHUTE.items()],
            "hypotheses": [{"nom": NOMS[k], "rendement": r, "volatilite": v} for k, (r, v) in hyp.items()]}
