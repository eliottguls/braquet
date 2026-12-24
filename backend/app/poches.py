"""Jauges des poches : montant, date et versement liés, et partage mois par mois de l'argent disponible.

Calculs purs, sans base ni moteur : l'écran Jauges les rappelle à chaque mouvement de curseur.
Une poche : {id, nom, debut, cible, mois, versement, taux (% par an), ferme, pause, tous_les}.
`ferme` : la date ne bouge pas ; changer le versement change alors le montant (retraite). Sinon il change la date.
`tous_les` : nombre de mois entre deux achats (vélo, téléphone…) ; à sa date, la poche se vide et repart de zéro.
"""
from __future__ import annotations

LIMITE = 600        # 50 ans
INFLATION = 0.02


def _rm(p: dict) -> float:
    return (1 + p["taux"] / 100) ** (1 / 12) - 1


def _prime(plan: dict, p: dict, i: int) -> float:
    """Prime annuelle reçue par cette poche au i-ème mois."""
    return plan["prime"] if plan["prime_poche"] == p["id"] and (plan["mois_actuel"] - 1 + i) % 12 == plan["prime_mois"] - 1 else 0.0


def futur(plan: dict, p: dict, versement: float, n: int) -> float:
    r, b = _rm(p), p["debut"]
    for i in range(1, n + 1):
        b = b * (1 + r) + versement + _prime(plan, p, i)
    return b


def besoin(plan: dict, p: dict) -> float:
    """Versement par mois qui atteint le montant visé à la date visée."""
    zero = futur(plan, p, 0.0, p["mois"])
    return max(0.0, (p["cible"] - zero) / (futur(plan, p, 1.0, p["mois"]) - zero))


def suite(plan: dict, p: dict) -> float:
    """Versement par mois une fois le premier achat passé, pour une poche qui se répète."""
    return besoin(plan, {**p, "debut": 0.0, "mois": p["tous_les"]}) if p.get("tous_les") else 0.0


def duree(plan: dict, p: dict) -> int | None:
    """Nombre de mois pour atteindre le montant visé avec le versement choisi."""
    r, b = _rm(p), p["debut"]
    for i in range(1, LIMITE + 1):
        b = b * (1 + r) + p["versement"] + _prime(plan, p, i)
        if b >= p["cible"] - 0.5:
            return i
    return None


def ajuster(plan: dict, change: dict | None) -> None:
    """Recalcule la valeur liée à celle que l'utilisateur vient de bouger."""
    champ = (change or {}).get("champ")
    if champ in ("prime", "prime_poche", "tout"):       # la prime ne touche que la poche qui la reçoit, et celle qui la perd
        for p in plan["poches"]:
            if champ == "tout" or p["id"] in (plan["prime_poche"], change.get("ancien")):
                p["versement"] = besoin(plan, p)
        return
    p = next((x for x in plan["poches"] if x["id"] == (change or {}).get("id")), None)
    if p is None:
        return
    if champ in ("cible", "mois", "taux"):
        p["versement"] = besoin(plan, p)
    elif champ == "versement":
        if p["ferme"]:
            p["cible"] = max(1.0, float(round(futur(plan, p, p["versement"], p["mois"]))))
        else:
            p["mois"] = duree(plan, p) or LIMITE


def partager(plan: dict) -> dict:
    """Avance mois par mois avec l'argent vraiment disponible. Les premières poches de la liste sont servies d'abord ;
    une poche en retard rattrape ensuite avec ce que les autres n'utilisent plus."""
    capacite = max(0.0, plan["salaire"] - plan["depenses"])
    poches = [p for p in plan["poches"] if not p["pause"]]
    st = {p["id"]: {"b": p["debut"], "plan": p["debut"], "atteint": 0, "retard": False,
                    "premier": 0, "date": p["mois"], "verse": p["versement"]} for p in poches}
    repete = {p["id"]: suite(plan, p) for p in poches if p.get("tous_les") and not p["ferme"]}
    reste = next((p for p in poches if p["ferme"] and p["id"] == plan["reste_poche"]), None)
    for i in range(1, LIMITE + 1):
        a = capacite
        for p in poches:                    # achat passé : la poche repart de zéro
            o = st[p["id"]]
            if p["id"] in repete and o["atteint"] and i > max(o["date"], o["atteint"]):
                o.update(b=max(0.0, o["b"] - p["cible"]), plan=0.0, atteint=0, date=i - 1 + p["tous_les"], verse=repete[p["id"]])
        for p in poches:
            o, g, pr = st[p["id"]], 1 + _rm(p), _prime(plan, p, i)
            if p["ferme"]:
                if i <= p["mois"]:
                    x = min(p["versement"], a)
                    o["b"], a = o["b"] * g + pr + x, a - x
                continue
            if o["atteint"]:
                continue
            o["b"] = o["b"] * g + pr
            if i <= o["date"]:
                o["plan"] = min(p["cible"], o["plan"] * g + pr + o["verse"])
            x = max(0.0, min(o["verse"], a, p["cible"] - o["b"]))
            o["b"], a = o["b"] + x, a - x
        for p in poches:
            o = st[p["id"]]
            if p["ferme"] or o["atteint"]:
                continue
            x = max(0.0, min(a, (p["cible"] if i >= o["date"] else o["plan"]) - o["b"]))
            o["b"], a = o["b"] + x, a - x
            if o["b"] >= p["cible"] - 1:
                o["atteint"] = i
                o["premier"] = o["premier"] or i
            elif not o["premier"] and i < p["mois"] and o["b"] < o["plan"] - 1:
                o["retard"] = True
        if reste and i <= reste["mois"]:
            st[reste["id"]]["b"] += a
    return st


def phases(plan: dict) -> list[dict]:
    """Ce que les poches demandent par mois, période après période."""
    poches, debut, out = [p for p in plan["poches"] if not p["pause"]], 0, []
    for fin in sorted({p["mois"] for p in poches}):
        montants = [(p["id"], p["versement"] if p["mois"] >= fin else 0.0 if p["ferme"] else suite(plan, p)) for p in poches]
        parts = [{"id": i, "montant": round(v, 2)} for i, v in montants if v > 0]
        out.append({"de": debut, "a": fin, "parts": parts, "total": round(sum(x["montant"] for x in parts), 2)})
        debut = fin
    return out


def calculer(plan: dict, change: dict | None = None) -> dict:
    ajuster(plan, change)
    st, ph = partager(plan), phases(plan)
    rows = []
    for p in plan["poches"]:
        o, row = st.get(p["id"]), {**p, "cible": round(p["cible"], 2), "versement": round(p["versement"], 2), "bilan": None, "suite": round(suite(plan, p), 2)}
        if o:
            if p["ferme"]:
                b = o["b"]
                row["bilan"] = {"tenu": b >= p["cible"] - 50, "manque": round(max(0.0, p["cible"] - b), 2), "obtenu": round(b, 2),
                                "obtenu_reel": round(b / (1 + INFLATION) ** (p["mois"] / 12), 2)}
            else:
                row["bilan"] = {"tenu": 0 < o["premier"] <= p["mois"], "atteint": o["premier"] or None, "retard_rattrape": o["retard"]}
        rows.append(row)
    actives = [r["bilan"]["tenu"] for r in rows if r["bilan"] and r.get("regle", True)]
    capacite, demande = plan["salaire"] - plan["depenses"], ph[0]["total"] if ph else 0.0
    return {**plan, "poches": rows, "tenus": sum(actives), "actives": len(actives), "phases": ph, "capacite": round(capacite, 2), "demande": demande, "ecart": round(capacite - demande, 2)}
