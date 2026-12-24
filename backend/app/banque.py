"""Connecteur bancaire Enable Banking (DSP2, lecture seule).

Principe :
- Enable Banking est un prestataire agréé d'information sur les comptes. L'appli « Braquet » créée dans son
  tableau de bord n'a que le service Account Information : aucune fonction de paiement n'est appelée ici.
- La clé privée (.pem téléchargée à l'inscription) reste dans le dossier data/ du PC, jamais versionné.
  Chaque appel est signé par un JWT RS256 dont l'en-tête porte l'identifiant de l'appli (kid).
- La banque renvoie vers une page HTTPS enregistrée chez Enable Banking (retour-banque.html sur GitHub Pages),
  qui renvoie aussitôt vers Braquet (127.0.0.1 ou l'adresse Tailscale) avec le code dans le fragment #.
- Une synchronisation écrit les mouvements et les soldes dans Relevés/<id_compte>/banque-*.csv, puis réimporte :
  le classeur et les relevés restent la seule source de vérité, et les doublons sont écartés comme pour un CSV.
"""
from __future__ import annotations

import base64
import csv
import datetime as dt
import hashlib
import io
import re
import secrets
import time
from pathlib import Path

API = "https://api.enablebanking.com"
DEFAULT_REDIRECT = "https://eliottguls.github.io/braquet/retour-banque.html"
MAX_CONSENT_DAYS = 180
ORIGIN_RE = re.compile(r"^(http://(127\.0\.0\.1|localhost):8765|https://[a-z0-9-]+\.[a-z0-9-]+\.ts\.net)$")
BALANCE_PREF = ["CLBD", "ITBD", "XPCD", "CLAV", "ITAV", "OPBD", "OTHR"]


class BanqueError(Exception):
    pass


# ------------------------------------------------------------------ configuration et clé
def key_path(data_dir: Path, app_id: str | None) -> Path | None:
    """La clé est cherchée dans data/ : <app_id>.pem, enablebanking.pem, ou le seul .pem présent."""
    cands = []
    if app_id:
        cands.append(data_dir / f"{app_id}.pem")
    cands.append(data_dir / "enablebanking.pem")
    for c in cands:
        if c.is_file():
            return c
    pems = sorted(data_dir.glob("*.pem"))
    return pems[0] if len(pems) == 1 else None


def make_jwt(app_id: str, private_key: bytes, now: int | None = None) -> str:
    import jwt  # PyJWT[crypto]
    iat = int(now if now is not None else time.time())
    return jwt.encode({"iss": "enablebanking.com", "aud": "api.enablebanking.com", "iat": iat, "exp": iat + 3600},
                      private_key, algorithm="RS256", headers={"kid": app_id})


class Client:
    def __init__(self, app_id: str, key_file: Path, http=None):
        self.app_id = app_id
        self.key = key_file.read_bytes()
        self.http = http

    def request(self, method: str, path: str, **kw) -> dict:
        import httpx
        headers = {"Authorization": f"Bearer {make_jwt(self.app_id, self.key)}"}
        client = self.http or httpx
        try:
            r = client.request(method, API + path, headers=headers, timeout=40, **kw)
        except httpx.HTTPError as exc:
            raise BanqueError(f"Enable Banking injoignable : {exc}") from exc
        if r.status_code >= 400:
            try:
                j = r.json()
                msg = j.get("message") or j.get("detail") or j.get("error")
            except ValueError:
                msg = r.text[:200]
            raise BanqueError(f"Enable Banking a répondu {r.status_code} : {msg}")
        return r.json() if r.content else {}


# ------------------------------------------------------------------ état « state » du parcours
def encode_state(origin: str) -> tuple[str, str]:
    """state = jeton aléatoire + adresse de retour (base64url) ; la page relais ne renvoie que vers Braquet."""
    if not ORIGIN_RE.match(origin):
        raise BanqueError("Adresse de Braquet inattendue : ouvre l'app sur ton PC ou par Tailscale.")
    token = secrets.token_urlsafe(18)
    b64 = base64.urlsafe_b64encode(origin.encode()).decode().rstrip("=")
    return token, f"{token}.{b64}"


def decode_state(state: str) -> tuple[str, str | None]:
    token, _, b64 = (state or "").partition(".")
    try:
        origin = base64.urlsafe_b64decode(b64 + "=" * (-len(b64) % 4)).decode()
    except (ValueError, UnicodeDecodeError):
        origin = None
    return token, origin if origin and ORIGIN_RE.match(origin) else None


# ------------------------------------------------------------------ conversions
def mask_iban(acc: dict) -> str | None:
    ident = acc.get("account_id") or {}
    iban = ident.get("iban") or (ident.get("other") or {}).get("identification")
    return f"•••• {str(iban)[-4:]}" if iban else None


def tx_row(t: dict) -> dict | None:
    """Une opération Enable Banking -> ligne de relevé (date, libellé, montant signé, identifiant). None si non comptabilisée."""
    if t.get("status") not in (None, "BOOK"):
        return None
    amt = t.get("transaction_amount") or {}
    try:
        x = abs(float(amt.get("amount")))
    except (TypeError, ValueError):
        return None
    if t.get("credit_debit_indicator") == "DBIT":
        x = -x
    d = t.get("booking_date") or t.get("value_date") or t.get("transaction_date")
    if not d:
        return None
    rem = " ".join(s for s in (t.get("remittance_information") or []) if s).strip()
    party = ((t.get("creditor") if x < 0 else t.get("debtor")) or {}).get("name")
    label = rem or party or t.get("note") or "(sans libellé)"
    label = re.sub(r"\s+", " ", label)[:140]
    tid = t.get("entry_reference")   # transaction_id peut changer d'un appel à l'autre
    if not tid:
        tid = "h" + hashlib.sha1(f"{d}|{label}|{x:.2f}".encode()).hexdigest()[:16]
    return {"id": str(tid), "date": d[:10], "libelle": label, "montant": round(x, 2)}


def number_twins(rows: list[dict]) -> list[dict]:
    """Deux opérations identiques le même jour restent deux opérations."""
    seen: dict[str, int] = {}
    for r in rows:
        n = seen[r["id"]] = seen.get(r["id"], 0) + 1
        if n > 1 and r["id"].startswith("h"):
            r["id"] += f"-{n}"
    return rows


GENERIC = {"compte", "comptes", "courant", "livret", "joint", "principal", "personnel", "epargne", "épargne", "account", "current", "main",
           "personal", "savings", "pocket", "eur", "usd", "gbp", "chf", "monsieur", "madame", "mme", "mlle", "revolut", "boursorama", "boursobank"}


def owner(sessions: list[dict]) -> frozenset[str]:
    """Prénom et nom du titulaire. Un nom de produit (« Compte EUR ») est passé ; deux titulaires différents : on ne devine pas."""
    names = [set(re.findall(r"[a-zà-ÿ]{3,}", (c.get("nom") or "").lower())) - GENERIC for x in sessions for c in x.get("comptes", [])]
    names = [n for n in names if len(n) >= 2]
    return frozenset(names[0]) if names and all(n == names[0] for n in names) else frozenset()


ACCOUNT_KINDS = {"CACC": "Compte courant", "TRAN": "Compte courant", "SVGS": "Livret"}


def ensure_accounts(cfg: dict, releves_dir: Path, taken: set[str]) -> int:
    """Crée le compte Braquet de chaque compte bancaire qui n'en a pas (sauf « Ne pas importer »)."""
    from .releves import slug, write_account
    used = set(taken) | {c.get("id_compte") for s in cfg.get("sessions", []) for c in s.get("comptes", [])}
    n = 0
    for sess in cfg.get("sessions", []):
        for acc in sess.get("comptes", []):
            if sess.get("statut") != "active" or acc.get("id_compte") or acc.get("ignore"):
                continue
            typ = ACCOUNT_KINDS.get(acc.get("type"), "Compte courant")
            base = slug(f"{typ} {sess['banque']}")
            cid, i = base, 2
            while cid in used:
                cid, i = f"{base}_{i}", i + 1
            used.add(cid)
            end = (acc.get("iban") or "")[-4:]
            write_account(releves_dir / cid, {"nom": f"{typ} {sess['banque']}" + (f" ({end})" if i > 2 and end else ""),
                                              "type": typ, "etablissement": sess["banque"]})
            acc["id_compte"] = cid
            n += 1
    return n


def move_files(releves_dir: Path, uid: str, old: str | None, new: str | None) -> None:
    """Change un compte bancaire de dossier ; « Ne pas importer » met ses fichiers de côté dans .ignores."""
    short = uid.replace("-", "")[:8]
    aside = releves_dir / ".ignores"
    src = releves_dir / old if old else aside
    dst = releves_dir / new if new else aside
    if src == dst or not src.is_dir():
        return
    for f in src.glob(f"banque-{short}*.csv"):
        dst.mkdir(parents=True, exist_ok=True)
        f.replace(dst / f.name)
    if old and not any(src.glob("*.csv")):     # plus rien dedans : le compte créé par l'app disparaît
        (src / "compte.json").unlink(missing_ok=True)


def pick_balance(balances: list[dict]) -> tuple[str, float] | None:
    best = None
    for b in balances or []:
        typ = b.get("balance_type") or "OTHR"
        rank = BALANCE_PREF.index(typ) if typ in BALANCE_PREF else len(BALANCE_PREF)
        try:
            amount = float((b.get("balance_amount") or {}).get("amount"))
        except (TypeError, ValueError):
            continue
        d = (b.get("reference_date") or b.get("last_change_date_time") or dt.date.today().isoformat())[:10]
        if best is None or rank < best[0]:
            best = (rank, d, amount)
    return (best[1], best[2]) if best else None


def merge_csv(path: Path, rows: list[dict], key: str, fields: list[str]) -> int:
    """Ajoute des lignes à un CSV (séparateur ;) sans doublon sur `key`. Renvoie le nombre de lignes nouvelles."""
    existing: dict[str, dict] = {}
    if path.is_file():
        for r in csv.DictReader(io.StringIO(path.read_text(encoding="utf-8-sig")), delimiter=";"):
            if r.get(key):
                existing[r[key]] = r
    new = 0
    for r in rows:
        k = str(r[key])
        if k not in existing:
            new += 1
        existing[k] = {f: r.get(f, "") for f in fields}
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=fields, delimiter=";", lineterminator="\n")
    w.writeheader()
    for r in sorted(existing.values(), key=lambda r: (r.get("date") or "", str(r.get(key)))):
        w.writerow({f: r.get(f, "") for f in fields})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(out.getvalue(), encoding="utf-8")
    return new


# ------------------------------------------------------------------ parcours et synchronisation
def list_banks(client: Client, country: str = "FR") -> list[dict]:
    data = client.request("GET", "/aspsps", params={"country": country, "psu_type": "personal"})
    out = []
    for a in data.get("aspsps", []):
        secs = a.get("maximum_consent_validity") or 0
        out.append({"nom": a.get("name"), "pays": a.get("country"), "logo": a.get("logo"),
                    "jours_max": min(MAX_CONSENT_DAYS, int(secs // 86400)) if secs else None, "beta": a.get("beta")})
    return sorted(out, key=lambda b: (b["nom"] or "").lower())


def start_auth(client: Client, cfg: dict, bank: str, country: str, origin: str) -> str:
    banks = {b["nom"]: b for b in list_banks(client, country)}
    if bank not in banks:
        raise BanqueError(f"Banque inconnue chez Enable Banking : {bank}")
    days = banks[bank]["jours_max"] or 90
    valid_until = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=days)).isoformat(timespec="seconds")
    token, state = encode_state(origin)
    body = {"access": {"valid_until": valid_until, "balances": True, "transactions": True},
            "aspsp": {"name": bank, "country": country}, "state": state,
            "redirect_url": cfg.get("redirect_url") or DEFAULT_REDIRECT, "psu_type": "personal", "language": "fr"}
    r = client.request("POST", "/auth", json=body)
    pending = {k: v for k, v in (cfg.get("en_attente") or {}).items() if v.get("cree", 0) > time.time() - 3600}
    pending[token] = {"banque": bank, "pays": country, "cree": time.time()}
    cfg["en_attente"] = pending
    return r["url"]


def finish_auth(client: Client, cfg: dict, code: str, state: str) -> dict:
    token, _origin = decode_state(state)
    pend = (cfg.get("en_attente") or {}).pop(token, None)
    if not pend:
        raise BanqueError("Retour de la banque inattendu ou trop ancien : relance la connexion depuis Braquet.")
    s = client.request("POST", "/sessions", json={"code": code})
    accounts = [{"uid": a.get("uid"), "nom": a.get("name") or a.get("product") or "Compte", "iban": mask_iban(a),
                 "devise": a.get("currency"), "type": a.get("cash_account_type"), "id_compte": None,
                 "dernier_synchro": None} for a in s.get("accounts", []) if a.get("uid")]
    sess = {"session_id": s.get("session_id"), "banque": pend["banque"], "pays": pend["pays"],
            "valide_jusqu_au": (s.get("access") or {}).get("valid_until"), "comptes": accounts, "statut": "active"}
    # une liaison restée sans compte est remplacée par la nouvelle, pas ajoutée à côté
    cfg["sessions"] = [x for x in cfg.get("sessions", []) if x.get("session_id") != sess["session_id"]
                       and (x.get("comptes") or x.get("banque") != sess["banque"])] + [sess]
    return sess


def refresh_empty(client: Client, cfg: dict) -> int:
    """Une liaison sans compte est relue chez Enable Banking : les comptes ajoutés depuis arrivent, la raison est gardée sinon."""
    n = 0
    for sess in cfg.get("sessions", []):
        if sess.get("statut") != "active" or sess.get("comptes"):
            continue
        try:
            s = client.request("GET", f"/sessions/{sess['session_id']}")
            sess["statut_banque"] = s.get("status")
            for uid in s.get("accounts") or []:
                uid = uid if isinstance(uid, str) else (uid or {}).get("uid")
                if not uid:
                    continue
                a = client.request("GET", f"/accounts/{uid}/details")
                sess["comptes"].append({"uid": uid, "nom": a.get("name") or a.get("product") or "Compte", "iban": mask_iban(a),
                                        "devise": a.get("currency"), "type": a.get("cash_account_type"), "id_compte": None, "dernier_synchro": None})
                n += 1
        except BanqueError as exc:
            sess["statut_banque"] = str(exc)[:200]
    return n


def sync(client: Client, cfg: dict, releves_dir: Path, today: dt.date | None = None) -> dict:
    """Récupère soldes et opérations des comptes reliés à un id_compte et les écrit dans Relevés/<id_compte>/."""
    today = today or dt.date.today()
    total = {"comptes": 0, "mouvements": 0, "soldes": 0, "erreurs": []}
    for sess in cfg.get("sessions", []):
        if sess.get("statut") != "active":
            continue
        for acc in sess.get("comptes", []):
            target = acc.get("id_compte")
            if not target:
                continue
            uid = acc["uid"]
            try:
                params: dict = {}
                if acc.get("dernier_synchro"):
                    params["date_from"] = (dt.date.fromisoformat(acc["dernier_synchro"][:10]) - dt.timedelta(days=10)).isoformat()
                else:
                    params["strategy"] = "longest"
                rows = []
                while True:
                    try:
                        data = client.request("GET", f"/accounts/{uid}/transactions", params=params)
                    except BanqueError:
                        if params.get("strategy") != "longest" or rows:
                            raise
                        params = {}      # historique long refusé par la banque : période standard
                        continue
                    rows += [r for r in (tx_row(t) for t in data.get("transactions", [])) if r]
                    ck = data.get("continuation_key")
                    if not ck:
                        break
                    params = {**params, "continuation_key": ck}
                short = uid.replace("-", "")[:8]
                number_twins(rows)
                total["mouvements"] += merge_csv(releves_dir / target / f"banque-{short}.csv", rows, "id",
                                                 ["date", "libelle", "montant", "id"])
                bal = pick_balance(client.request("GET", f"/accounts/{uid}/balances").get("balances", []))
                if bal:
                    total["soldes"] += merge_csv(releves_dir / target / f"banque-{short}-soldes.csv",
                                                 [{"date": bal[0], "solde": f"{bal[1]:.2f}"}], "date", ["date", "solde"])
                acc["dernier_synchro"] = dt.datetime.now().isoformat(timespec="seconds")
                total["comptes"] += 1
            except BanqueError as exc:
                msg = str(exc)
                if any(k in msg for k in ("EXPIRED", "REVOKED", "CLOSED", "expired", "revoked")):
                    sess["statut"] = "expiree"
                total["erreurs"].append(f"{acc.get('nom')} : {msg}")
    return total
