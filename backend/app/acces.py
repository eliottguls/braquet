"""Ouvrir Braquet sur son téléphone avec Tailscale.

L'app reste à l'écoute de 127.0.0.1 uniquement. Tailscale Serve la publie en HTTPS, avec un vrai
certificat, à une adresse https://<machine>.<tailnet>.ts.net que seuls tes appareils connectés à
Tailscale peuvent ouvrir. Rien n'est exposé sur internet. Le partage se lance une fois avec
`tailscale serve --bg 8765` (fichier telephone.bat) et Tailscale le garde après un redémarrage.
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

CANDIDATES = [r"C:\Program Files\Tailscale\tailscale.exe", r"C:\Program Files (x86)\Tailscale\tailscale.exe",
              "/Applications/Tailscale.app/Contents/MacOS/Tailscale"]


def find_cli() -> str | None:
    exe = shutil.which("tailscale")
    if exe:
        return exe
    return next((p for p in CANDIDATES if Path(p).exists()), None)


def _run(cli: str, args: list[str], timeout: float = 4.0) -> str | None:
    try:
        out = subprocess.run([cli, *args], capture_output=True, text=True, timeout=timeout,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.stdout if out.returncode == 0 else None


def parse_status(status_json: str | None, serve_json: str | None, port: int = 8765) -> dict:
    """Traduit les sorties JSON de `tailscale status` et `tailscale serve status` pour l'écran Import."""
    out = {"installe": True, "connecte": False, "etat": None, "machine": None, "adresse": None,
           "partage_actif": False, "commande": f"tailscale serve --bg {port}"}
    try:
        st = json.loads(status_json) if status_json else {}
    except ValueError:
        st = {}
    me = st.get("Self") or {}
    out["etat"] = st.get("BackendState")
    out["connecte"] = st.get("BackendState") == "Running" and bool(me.get("Online", True))
    dns = (me.get("DNSName") or "").rstrip(".")
    out["machine"] = me.get("HostName") or (dns.split(".")[0] if dns else None)
    try:
        sv = json.loads(serve_json) if serve_json else {}
    except ValueError:
        sv = {}
    for hostport, conf in (sv.get("Web") or {}).items():
        for handler in (conf.get("Handlers") or {}).values():
            target = str(handler.get("Proxy") or "")
            if target.rstrip("/").endswith(f":{port}"):
                host, _, p = hostport.rpartition(":")
                out["partage_actif"] = True
                out["adresse"] = f"https://{host}/" if p in ("", "443") else f"https://{host}:{p}/"
    if not out["adresse"] and dns and out["partage_actif"]:
        out["adresse"] = f"https://{dns}/"
    return out


def status(port: int = 8765) -> dict:
    cli = find_cli()
    if not cli:
        return {"installe": False, "connecte": False, "etat": None, "machine": None, "adresse": None,
                "partage_actif": False, "commande": f"tailscale serve --bg {port}"}
    return parse_status(_run(cli, ["status", "--json"]), _run(cli, ["serve", "status", "--json"]), port)
