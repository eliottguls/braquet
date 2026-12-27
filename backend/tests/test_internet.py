"""Porte publique : connexion, essais limités, consultation seule. Aucune donnée réelle."""
import base64
import json
import re
import time

import pytest
from fastapi.testclient import TestClient

from app import internet
from app import main as m

MDP = "phrase de passe fictive 42"
HOTE = "https://pc.reseau-test.ts.net:8443"
LOCAL = {"Origin": "http://127.0.0.1:8765"}


class Horloge:
    t = 1_800_000_000.0

    def __call__(self):
        return self.t


@pytest.fixture
def monde(tmp_path, monkeypatch):
    h = Horloge()
    a = internet.Acces(tmp_path, h)
    monkeypatch.setattr(m, "ACCES_NET", a)
    pub = TestClient(internet.Porte(m.app, a, m.DIST), base_url=HOTE, follow_redirects=False)
    return a, h, pub, TestClient(m.app, base_url="http://127.0.0.1:8765")


def activer(a, h):
    secret = a.preparer(MDP)["secret"].replace(" ", "")
    a.confirmer(internet.code_totp(secret, int(h.t // 30)))
    h.t += 30
    return secret


def entrer(pub, secret, h, mdp=MDP, code=None, ip="203.0.113.7", origine=HOTE):
    return pub.post("/connexion", data={"mdp": mdp, "code": code or internet.code_totp(secret, int(h.t // 30))},
                    headers={"Origin": origine, "X-Forwarded-For": ip})


def test_totp_conforme_rfc6238():
    s = base64.b32encode(b"12345678901234567890").decode()
    assert [internet.code_totp(s, t // 30) for t in (59, 1111111109, 20000000000)] == ["287082", "081804", "353130"]


def test_ferme_sans_reglage(monde):
    a, _, pub, _ = monde
    for p in ("/", "/connexion", "/api/summary"):
        assert pub.get(p).status_code == 403
    a.fichier.write_text("abîmé")
    assert pub.get("/connexion").status_code == 403


def test_rien_sans_connexion(monde):
    a, h, pub, _ = monde
    activer(a, h)
    routes = {r.path for r in m.app.routes if hasattr(r, "path")}
    for p in routes:
        r = pub.get(re.sub(r"\{.*?\}", "x", p))
        assert r.status_code in (200, 303, 401), p
        if r.status_code == 200:
            assert p == "/connexion"
    assert pub.get("/").headers["location"] == "/connexion"
    assert pub.get("/", headers={"Cookie": f"{internet.COOKIE}=faux"}).status_code == 303
    page = pub.get("/connexion")
    assert "Braquet" not in page.text and page.headers["x-frame-options"] == "DENY"


def test_connexion_et_consultation_seule(monde):
    a, h, pub, _ = monde
    secret = activer(a, h)
    r = entrer(pub, secret, h)
    assert r.status_code == 303 and r.headers["location"] == "/"
    c = r.headers["set-cookie"]
    assert c.startswith("__Host-") and all(x in c for x in ("HttpOnly", "Secure", "SameSite=strict", "Path=/"))
    assert pub.get("/").status_code == 200 and pub.get("/api/status").status_code == 200
    assert pub.get("/api/status").headers["cache-control"] == "no-store"
    # toute écriture, et toute lecture sensible, est refusée même connecté
    for r_ in m.app.routes:
        for methode in (getattr(r_, "methods", None) or set()) - {"GET", "HEAD", "OPTIONS"}:
            if r_.path in internet.CALCULS:
                continue
            assert pub.request(methode, re.sub(r"\{.*?\}", "x", r_.path), headers={"Origin": HOTE}).status_code == 403, r_.path
    for p in ("/api/banque", "/api/banque/diagnostic", "/api/acces", "/api/internet", "/internet", "/api/docs", "/api/openapi.json", "/api/releves"):
        assert pub.get(p).status_code in (403, 404), p
    texte = a.fichier.read_text()
    assert MDP not in texte and c.split("=", 1)[1].split(";")[0] not in texte


def test_un_code_ne_sert_quune_fois_et_erreur_unique(monde):
    a, h, pub, _ = monde
    secret = activer(a, h)
    code = internet.code_totp(secret, int(h.t // 30))
    faux_mdp, faux_code = entrer(pub, secret, h, mdp="x" * 20), entrer(pub, secret, h, code="000000")
    assert faux_mdp.status_code == faux_code.status_code == 401 and faux_mdp.text == faux_code.text
    assert entrer(pub, secret, h, code=code).status_code == 303
    assert entrer(pub, secret, h, code=code).status_code == 401


def test_essais_limites(monde):
    a, h, pub, _ = monde
    secret = activer(a, h)
    assert [entrer(pub, secret, h, code="000000").status_code for _ in range(5)] == [401] * 4 + [429]
    assert entrer(pub, secret, h).status_code == 429                              # même avec les bons identifiants
    assert entrer(pub, secret, h, ip="198.51.100.4").status_code == 303           # une autre adresse n'est pas punie
    h.t += 61
    assert entrer(pub, secret, h).status_code == 303
    assert internet.cle_ip("2001:db8::1") == internet.cle_ip("2001:db8::ffff")


def test_robot_a_mille_adresses():
    f = internet.Freins()
    for i in range(internet.ESSAIS_TOUS):
        assert f.attente("nouvelle", 1000) == 0
        f.echec(f"10.0.0.{i}", 1000)
    assert f.attente("nouvelle", 1000) == internet.FENETRE_TOUS
    assert f.attente("nouvelle", 1000 + internet.FENETRE_TOUS + 1) == 0


def test_sessions_expirent_et_se_coupent(monde):
    a, h, pub, _ = monde
    secret = activer(a, h)

    def entre():
        h.t += 60
        assert entrer(pub, secret, h).status_code == 303
    entre()
    h.t += internet.INACTIVITE + 1
    assert pub.get("/api/status").status_code == 401
    entre()
    debut = h.t
    while h.t < debut + internet.DUREE_MAX - 1200:
        h.t += 1200
        assert pub.get("/api/status").status_code == 200 or h.t >= debut + internet.DUREE_MAX
    h.t = debut + internet.DUREE_MAX
    assert pub.get("/api/status").status_code == 401
    entre()
    jeton = pub.cookies[internet.COOKIE]
    pub.get("/deconnexion")
    assert pub.get("/api/status", headers={"Cookie": f"{internet.COOKIE}={jeton}"}).status_code == 401
    entre()
    a.couper()
    assert pub.get("/api/status").status_code == 403


def test_requetes_piegees(monde):
    a, h, pub, _ = monde
    secret = activer(a, h)
    assert entrer(pub, secret, h, origine="https://pirate.example").status_code == 403
    assert pub.post("/connexion", data={"mdp": MDP, "code": "1"}).status_code == 403
    assert pub.get("/connexion", headers={"Host": "127.0.0.1:8765"}).status_code == 421
    assert pub.post("/connexion", content=b"mdp=" + b"a" * 9000, headers={"Origin": HOTE, "Content-Type": "application/x-www-form-urlencoded"}).status_code == 413
    assert entrer(pub, secret, h).status_code == 303
    for p in ("/%2e%2e/%2e%2e/backend/app/main.py", "/..%2f..%2fCLAUDE.md", "/assets/..%2f..%2f..%2fCLAUDE.md", "//etc/passwd", "/%2fetc%2fpasswd"):
        assert pub.get(p).status_code in (403, 404), p


def test_app_habituelle_ne_sert_que_linterface(monde):
    *_, local = monde
    for p in ("/%2e%2e/%2e%2e/CLAUDE.md", "/..%2f..%2fbackend/requirements.txt", "/%2fetc%2fpasswd"):
        r = local.get(p)
        assert "<!doctype html>" in r.text.lower(), p
    assert local.get("/api/status", headers={"Tailscale-Funnel-Request": "?1"}).status_code == 403


def test_reglage_depuis_lapp_seulement(monde):
    a, h, _, local = monde
    corps = {"mot_de_passe": MDP}
    assert local.post("/api/internet/preparer", json=corps).status_code == 403
    assert local.post("/api/internet/preparer", json=corps, headers={"Origin": "https://pirate.example"}).status_code == 403
    assert local.get("/internet", headers={"Host": "pirate.example"}).status_code == 403
    assert local.post("/api/internet/preparer", json={"mot_de_passe": "court"}, headers=LOCAL).status_code == 400
    r = local.post("/api/internet/preparer", json=corps, headers=LOCAL).json()
    assert r["qr"].startswith("<svg") and not a.actif()
    assert local.post("/api/internet/confirmer", json={"code": "abc"}, headers=LOCAL).status_code == 400
    code = internet.code_totp(r["secret"].replace(" ", ""), int(h.t // 30))
    assert local.post("/api/internet/confirmer", json={"code": code}, headers=LOCAL).json()["actif"]
    assert local.post("/api/internet/couper", json={}, headers=LOCAL).json()["actif"] is False


def test_lecture_de_funnel():
    def conf(port_app):
        return json.dumps({"Web": {"pc.t.ts.net:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8765"}}},
                                   "pc.t.ts.net:8443": {"Handlers": {"/": {"Proxy": f"http://127.0.0.1:{port_app}"}}}},
                           "AllowFunnel": {"pc.t.ts.net:8443": True}})
    assert internet.funnel(conf(8766)) == {"ouvert": True, "adresse": "https://pc.t.ts.net:8443/", "danger": False}
    assert internet.funnel(conf(8765))["danger"] and not internet.funnel(None)["ouvert"]


def test_deux_ports(tmp_path, monkeypatch):
    """Les deux serveurs démarrent et s'arrêtent ensemble."""
    import httpx
    import socket
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    vrai = internet._Serveur.demarrer
    monkeypatch.setattr(internet._Serveur, "demarrer", lambda self, porte: vrai(self, porte, port))
    monkeypatch.setattr(m, "ACCES_NET", internet.Acces(tmp_path))
    with TestClient(m.app):
        for _ in range(40):
            try:
                assert httpx.get(f"http://127.0.0.1:{port}/", headers={"Host": "pc.t.ts.net"}, trust_env=False).status_code == 403
                break
            except httpx.ConnectError:
                time.sleep(.05)
        else:
            pytest.fail("la porte publique ne répond pas")
    with pytest.raises(httpx.ConnectError):
        httpx.get(f"http://127.0.0.1:{port}/", trust_env=False)
