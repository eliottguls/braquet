"""Ouvrir Braquet depuis n'importe quel navigateur, avec Tailscale Funnel.

Deux portes séparées, pour qu'aucun en-tête ne décide de la confiance :
- 127.0.0.1:8765 : l'app habituelle (ce PC, et les appareils Tailscale par `tailscale serve`) ;
- 127.0.0.1:8766 : la porte publique, seule visée par `tailscale funnel`. Tout y passe par `Porte` : mot de passe et
  code à usage unique exigés, consultation seulement, et uniquement les adresses listées ici.
Sans connexion configurée, la porte publique refuse tout. Le réglage se fait depuis l'app habituelle (/internet).
"""
from __future__ import annotations

import asyncio
import base64
import contextlib
import datetime as dt
import hashlib
import hmac
import html
import ipaddress
import json
import os
import re
import secrets
import socket
import struct
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, quote

from starlette.responses import HTMLResponse, JSONResponse, RedirectResponse

PORT = 8766
PORT_PUBLIC = 8443
COOKIE = "__Host-braquet"
INACTIVITE = 30 * 60           # secondes sans requête avant déconnexion
DUREE_MAX = 12 * 3600          # une session ne dure jamais plus longtemps
MDP_MIN, MDP_MAX = 14, 200
CORPS_MAX = 4096
ESSAIS_IP = 5                  # échecs avant une pause pour une adresse, doublée à chaque échec suivant
PAUSE_MAX = 3600
ESSAIS_TOUS, FENETRE_TOUS = 40, 900
SCRYPT = {"n": 2 ** 15, "r": 8, "p": 1, "maxmem": 64 * 1024 * 1024, "dklen": 32}
HOTE_RE = re.compile(r"^[a-z0-9-]+\.[a-z0-9-]+\.ts\.net(:\d{1,5})?$")
HOTE_LOCAL_RE = re.compile(r"^((127\.0\.0\.1|localhost):8765|[a-z0-9-]+\.[a-z0-9-]+\.ts\.net)$")

# ce que la porte publique laisse lire ; tout le reste (banque, import, réglages, documentation) est refusé
LECTURE = re.compile(r"^/api/(status|summary|accounts(/[^/]+)?|positions|securities/[^/]+|goals|analysis|fees|diversification|budget"
                     r"|budget/prevu|abonnements|conseils|economies|performance-mensuelle|mouvements|projection|bilan-mensuel"
                     r"|dividends|placements|strategie|propositions|poches|taxes|rebalance|credits|soldes|imports)$")
CALCULS = {"/api/poches/calcul"}   # POST qui n'écrit rien


# ------------------------------------------------------------------ mot de passe et code à usage unique
def hacher(mdp: str, sel: bytes) -> bytes:
    return hashlib.scrypt(mdp.encode("utf-8"), salt=sel, **SCRYPT)


def code_totp(secret: str, compteur: int) -> str:
    cle = base64.b32decode(secret)
    h = hmac.new(cle, struct.pack(">Q", compteur), hashlib.sha1).digest()
    i = h[-1] & 15
    return f"{(struct.unpack('>I', h[i:i + 4])[0] & 0x7FFFFFFF) % 1_000_000:06d}"


def compteur_valide(secret: str, code: str, dernier: int, now: float) -> int | None:
    """Compteur du code s'il est bon et jamais utilisé (30 secondes de décalage d'horloge acceptées)."""
    trouve = None
    actuel = int(now // 30)
    for c in (actuel - 1, actuel, actuel + 1):
        if hmac.compare_digest(code_totp(secret, c).encode(), code.encode("utf-8")) and c > dernier:
            trouve = c
    return trouve


def cle_ip(ip: str) -> str:
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return "inconnue"
    return str(ipaddress.ip_network(f"{a}/64", strict=False)) if a.version == 6 else str(a)


class Freins:
    """Limite les essais, par adresse et au total. En mémoire : seul un redémarrage de Braquet les efface."""

    def __init__(self):
        self.ip: dict[str, tuple[int, float]] = {}      # adresse -> (échecs, bloquée jusqu'à)
        self.tous: list[float] = []

    def attente(self, ip: str, now: float) -> int:
        self.tous = [t for t in self.tous if t > now - FENETRE_TOUS]
        reste = self.ip.get(ip, (0, 0))[1] - now
        if len(self.tous) >= ESSAIS_TOUS:
            reste = max(reste, self.tous[0] + FENETRE_TOUS - now)
        return max(0, int(reste + 0.999))

    def echec(self, ip: str, now: float) -> None:
        self.tous.append(now)
        n = self.ip.get(ip, (0, 0))[0] + 1
        pause = min(PAUSE_MAX, 60 * 2 ** min(n - ESSAIS_IP, 10)) if n >= ESSAIS_IP else 0
        self.ip[ip] = (n, now + pause)
        if len(self.ip) > 5000:                          # un robot à mille adresses ne remplit pas la mémoire
            self.ip = dict(sorted(self.ip.items(), key=lambda x: x[1][1])[-2500:])

    def succes(self, ip: str) -> None:
        self.ip.pop(ip, None)


class Acces:
    """Identifiants (data/acces-internet.json) et sessions ouvertes (en mémoire)."""

    def __init__(self, dossier: Path, horloge=time.time):
        self.fichier = Path(dossier) / "acces-internet.json"
        self.horloge = horloge
        self.verrou = threading.Lock()
        self.freins = Freins()
        self.sessions: dict[str, dict] = {}
        self.en_attente: dict | None = None

    def lire(self) -> dict:
        try:
            return json.loads(self.fichier.read_text(encoding="utf-8"))
        except (OSError, ValueError):       # absent ou abîmé : la porte reste fermée
            return {}

    def _ecrire(self, conf: dict) -> None:
        tmp = self.fichier.with_suffix(".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(conf, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.fichier)

    def actif(self) -> bool:
        c = self.lire()
        return bool(c.get("actif") and c.get("mdp") and c.get("sel") and c.get("secret"))

    # réglage, depuis l'app habituelle seulement
    def preparer(self, mdp: str) -> dict:
        if not MDP_MIN <= len(mdp) <= MDP_MAX:
            raise ValueError(f"Choisis un mot de passe de {MDP_MIN} à {MDP_MAX} caractères.")
        if len(set(mdp)) < 6:
            raise ValueError("Ce mot de passe est trop répétitif.")
        sel, secret = secrets.token_bytes(16), base64.b32encode(secrets.token_bytes(20)).decode()
        with self.verrou:
            self.en_attente = {"sel": sel.hex(), "mdp": hacher(mdp, sel).hex(), "secret": secret, "cree": self.horloge()}
        uri = f"otpauth://totp/{quote('Braquet')}?secret={secret}&issuer=Braquet"
        return {"secret": " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)), "uri": uri}

    def confirmer(self, code: str) -> None:
        with self.verrou:
            p, now = self.en_attente, self.horloge()
            if not p or p["cree"] < now - 900:
                raise ValueError("Réglage expiré : recommence avec le mot de passe.")
            c = compteur_valide(p["secret"], code, 0, now)
            if c is None:
                raise ValueError("Code incorrect. Vérifie l'heure de ton téléphone et essaie le code suivant.")
            self._ecrire({"actif": True, "sel": p["sel"], "mdp": p["mdp"], "secret": p["secret"], "dernier_code": c,
                          "journal": self.lire().get("journal", [])})
            self.en_attente = None
            self.sessions.clear()

    def couper(self) -> None:
        with self.verrou:
            conf = self.lire()
            if conf:
                self._ecrire({**conf, "actif": False})
            self.sessions.clear()

    def deconnecter_tout(self) -> None:
        with self.verrou:
            self.sessions.clear()

    # connexion
    def connecter(self, mdp: str, code: str, ip: str) -> tuple[str | None, int]:
        """(jeton, 0) si tout est bon, sinon (None, secondes à attendre). Un seul essai à la fois."""
        with self.verrou:
            now, cle = self.horloge(), cle_ip(ip)
            attente = self.freins.attente(cle, now)
            if attente:
                return None, attente
            if not self.actif():
                return None, 0
            conf = self.lire()
            # les deux sont toujours vérifiés : la réponse ne dit pas lequel est faux
            bon_mdp = hmac.compare_digest(hacher(mdp[:MDP_MAX + 1], bytes.fromhex(conf["sel"])), bytes.fromhex(conf["mdp"]))
            compteur = compteur_valide(conf["secret"], code, conf.get("dernier_code", 0), now)
            if not bon_mdp or compteur is None:
                self.freins.echec(cle, now)
                return None, self.freins.attente(cle, now)
            self.freins.succes(cle)
            conf["dernier_code"] = compteur
            quand = dt.datetime.fromtimestamp(now).isoformat(timespec="seconds")
            conf["journal"] = ([{"date": quand, "adresse": cle}] + conf.get("journal", []))[:20]
            self._ecrire(conf)
            jeton = secrets.token_urlsafe(32)
            self.sessions = {k: s for k, s in self.sessions.items() if self._vivante(s, now)}
            self.sessions[self._empreinte(jeton)] = {"debut": now, "vu": now}
            return jeton, 0

    @staticmethod
    def _empreinte(jeton: str) -> str:
        return hashlib.sha256(jeton.encode("utf-8")).hexdigest()

    @staticmethod
    def _vivante(s: dict, now: float) -> bool:
        return now - s["vu"] < INACTIVITE and now - s["debut"] < DUREE_MAX

    def valide(self, jeton: str | None) -> bool:
        if not jeton:
            return False
        with self.verrou:
            now, k = self.horloge(), self._empreinte(jeton)
            s = self.sessions.get(k)
            if not s or not self._vivante(s, now) or not self.actif():
                self.sessions.pop(k, None)
                return False
            s["vu"] = now
            return True

    def fermer(self, jeton: str | None) -> None:
        with self.verrou:
            self.sessions.pop(self._empreinte(jeton or ""), None)

    def etat(self) -> dict:
        c, now = self.lire(), self.horloge()
        return {"actif": self.actif(), "configure": bool(c.get("mdp")), "journal": c.get("journal", []),
                "sessions": sum(self._vivante(s, now) for s in list(self.sessions.values()))}


# ------------------------------------------------------------------ porte publique
STYLE = """*{box-sizing:border-box}body{margin:0;min-height:100vh;display:grid;place-items:center;background:#000;color:#f2f2f2;
font:16px/1.5 system-ui,sans-serif;padding:20px}main{width:100%;max-width:420px}h1{font-size:26px;margin:0 0 20px}
label{display:block;margin:16px 0 6px}input{width:100%;height:48px;padding:0 14px;font-size:16px;color:inherit;background:#161616;
border:1px solid #555;border-radius:10px}button{min-height:48px;margin-top:20px;padding:0 20px;border:0;border-radius:10px;font:600 16px system-ui,sans-serif;
background:#f1c086;color:#111;cursor:pointer}main>form>button{width:100%}:focus-visible{outline:2px solid #f1c086;outline-offset:2px}
.err{background:#3a1717;border-radius:10px;padding:12px 14px}.aide{color:#b5b5b5;font-size:14px}a{color:#f1c086}"""
CSP_PAGE = ("default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
CSP_APP = ("default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; "
           "object-src 'none'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")


def page_connexion(message: str = "", statut: int = 200, attente: int = 0) -> HTMLResponse:
    err = f'<p class="err" role="alert">{html.escape(message)}</p>' if message else ""
    r = HTMLResponse(f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex"><title>Connexion</title>
<style>{STYLE}</style></head><body><main><h1>Connexion</h1>{err}<form method="post" action="/connexion">
<label for="m">Mot de passe</label><input id="m" name="mdp" type="password" autocomplete="current-password" maxlength="{MDP_MAX}" required autofocus>
<label for="c">Code à 6 chiffres</label><input id="c" name="code" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9 ]*" maxlength="7" required>
<button>Se connecter</button></form></main></body></html>""", status_code=statut)
    if attente:
        r.headers["Retry-After"] = str(attente)
    return r


class Porte:
    """Application ASGI placée devant Braquet sur le port public."""

    def __init__(self, app, acces: Acces, dist: Path):
        self.app, self.acces, self.dist = app, acces, dist

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            await send({"type": "websocket.close", "code": 1008})
            return
        if scope["type"] != "http":
            return

        async def envoyer(message):
            if message["type"] == "http.response.start":
                pose = {b"strict-transport-security": b"max-age=31536000", b"x-content-type-options": b"nosniff",
                        b"x-frame-options": b"DENY", b"referrer-policy": b"same-origin", b"x-robots-tag": b"noindex, nofollow",
                        b"cache-control": b"no-store"}
                deja = {k.lower() for k, _ in message["headers"]}
                if b"content-security-policy" not in deja:
                    pose[b"content-security-policy"] = CSP_APP.encode()
                message = {**message, "headers": [(k, v) for k, v in message["headers"] if k.lower() not in pose] + list(pose.items())}
            await send(message)

        reponse = await self.filtre(scope, receive)
        await (reponse or self.app)({**scope, "porte_publique": True}, receive, envoyer)

    async def filtre(self, scope, receive):
        """Une réponse qui arrête la requête, ou None pour la laisser passer vers Braquet."""
        chemin, methode = scope["path"], scope["method"]
        tetes: dict[str, str] = {}
        for k, v in scope["headers"]:
            nom = k.decode("latin-1").lower()
            if nom in tetes and nom in ("host", "origin", "content-length", "x-forwarded-for"):
                return JSONResponse({"detail": "Requête refusée."}, 400)
            tetes[nom] = f"{tetes[nom]}; {v.decode('latin-1')}" if nom in tetes else v.decode("latin-1")
        hote = tetes.get("host", "").lower()
        if not HOTE_RE.match(hote):
            return JSONResponse({"detail": "Adresse refusée."}, 421)
        if not self.acces.actif():
            return JSONResponse({"detail": "Accès par internet désactivé."}, 403)
        if methode not in ("GET", "HEAD") and tetes.get("origin", "").lower() != f"https://{hote}":
            return JSONResponse({"detail": "Requête refusée."}, 403)
        jeton = next((c.strip()[len(COOKIE) + 1:] for c in tetes.get("cookie", "").split(";")
                      if c.strip().startswith(COOKIE + "=")), None)

        if chemin == "/connexion":
            if methode == "POST":
                return await self.connexion(tetes, receive)
            r = page_connexion() if methode in ("GET", "HEAD") else JSONResponse({"detail": "Requête refusée."}, 405)
            r.headers["Content-Security-Policy"] = CSP_PAGE
            return r
        if chemin == "/deconnexion" and methode in ("GET", "POST"):
            self.acces.fermer(jeton)
            r = RedirectResponse("/connexion", 303)
            r.delete_cookie(COOKIE, path="/", secure=True, httponly=True, samesite="strict")
            return r
        if not self.acces.valide(jeton):
            if chemin.startswith("/api/") or methode not in ("GET", "HEAD"):
                return JSONResponse({"detail": "Connexion expirée : recharge la page pour te reconnecter."}, 401)
            return RedirectResponse("/connexion", 303)
        if methode in ("GET", "HEAD") and self.lisible(chemin) or methode == "POST" and chemin in CALCULS:
            return None
        if chemin.startswith("/api/"):
            return JSONResponse({"detail": "Par internet, Braquet est en consultation seule. Fais ce changement sur ton PC ou avec Tailscale."}, 403)
        return JSONResponse({"detail": "Page introuvable."}, 404)

    def lisible(self, chemin: str) -> bool:
        if chemin == "/" or LECTURE.match(chemin):
            return True
        m = re.fullmatch(r"/(assets/)?([A-Za-z0-9][A-Za-z0-9._-]*)", chemin)
        return bool(m and (self.dist / (m[1] or "") / m[2]).is_file())

    async def connexion(self, tetes: dict, receive):
        corps = b""
        if not tetes.get("content-type", "").startswith("application/x-www-form-urlencoded"):
            return JSONResponse({"detail": "Requête refusée."}, 415)
        try:
            async with asyncio.timeout(10):
                while True:
                    m = await receive()
                    if m["type"] == "http.disconnect":
                        return JSONResponse({"detail": "Requête interrompue."}, 400)
                    corps += m.get("body", b"")
                    if len(corps) > CORPS_MAX:
                        return JSONResponse({"detail": "Requête trop longue."}, 413)
                    if not m.get("more_body"):
                        break
            champs = parse_qs(corps.decode("utf-8"), max_num_fields=4)
        except (TimeoutError, ValueError):
            return JSONResponse({"detail": "Requête refusée."}, 400)
        mdp, code = champs.get("mdp", [""])[0], re.sub(r"\s", "", champs.get("code", [""])[0])
        jeton, attente = await asyncio.to_thread(self.acces.connecter, mdp, code, tetes.get("x-forwarded-for", ""))
        if jeton:
            r = RedirectResponse("/", 303)
            r.set_cookie(COOKIE, jeton, path="/", secure=True, httponly=True, samesite="strict", max_age=DUREE_MAX)
            return r
        if attente:
            r = page_connexion(f"Trop d'essais. Réessaie dans {max(1, round(attente / 60))} min.", 429, attente)
        else:
            r = page_connexion("Mot de passe ou code incorrect. Un code ne sert qu'une fois : attends le suivant.", 401)
        r.headers["Content-Security-Policy"] = CSP_PAGE
        return r


# ------------------------------------------------------------------ serveur de la porte publique
class _Serveur:
    def __init__(self):
        self.serveur = self.tache = None
        self.ecoute = False

    async def demarrer(self, porte: Porte, port: int = PORT) -> None:
        import uvicorn

        class Discret(uvicorn.Server):      # Ctrl+C reste géré par le serveur principal
            @contextlib.contextmanager
            def capture_signals(self):
                yield

        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if os.name == "posix":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind(("127.0.0.1", port))
        except OSError:                     # port déjà pris : l'app habituelle marche quand même
            s.close()
            return
        conf = uvicorn.Config(porte, lifespan="off", ws="none", proxy_headers=False, server_header=False, access_log=False,
                              limit_concurrency=60, timeout_keep_alive=10, log_level="warning")
        self.serveur = Discret(conf)
        self.tache = asyncio.create_task(self.serveur.serve(sockets=[s]))
        self.ecoute = True

    async def arreter(self) -> None:
        if self.serveur:
            self.serveur.should_exit = True
            with contextlib.suppress(Exception):
                await asyncio.wait_for(self.tache, 5)
        self.ecoute = False


SERVEUR = _Serveur()


def funnel(serve_json: str | None) -> dict:
    """Lit `tailscale serve status --json` : adresse publique, et alerte si l'app sans connexion est publiée."""
    out = {"ouvert": False, "adresse": None, "danger": False}
    try:
        sv = json.loads(serve_json) if serve_json else {}
    except ValueError:
        return out
    blocs = [sv, *(sv.get("Foreground") or {}).values()]
    for b in blocs:
        for hp, ok in (b.get("AllowFunnel") or {}).items():
            if not ok:
                continue
            cibles = [str(h.get("Proxy") or "").rstrip("/") for h in (((b.get("Web") or {}).get(hp) or {}).get("Handlers") or {}).values()]
            if any(c.endswith(f":{PORT}") for c in cibles):
                hote, _, p = hp.rpartition(":")
                out |= {"ouvert": True, "adresse": f"https://{hote}/" if p == "443" else f"https://{hote}:{p}/"}
            if any(not c.endswith(f":{PORT}") for c in cibles):
                out["danger"] = True
    return out


def requete_locale(request) -> bool:
    """Réglages : seulement depuis Braquet lui-même, pas depuis un site ouvert dans le même navigateur."""
    hote = request.headers.get("host", "").lower()
    if not HOTE_LOCAL_RE.match(hote):
        return False
    if request.method == "GET":
        return True
    schema = "https" if hote.endswith(".ts.net") else "http"
    return request.headers.get("origin", "").lower() == f"{schema}://{hote}" and \
        request.headers.get("content-type", "").startswith("application/json")
