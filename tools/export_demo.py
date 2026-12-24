"""Exporte les réponses de l'API, calculées sur la démo fictive, en fichiers JSON statiques.

Sert à publier une démo sur GitHub Pages sans serveur : l'interface construite avec
VITE_DEMO=1 lit ces fichiers au lieu d'appeler l'API locale.
Usage : python tools/export_demo.py frontend/public/demo-api
"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "backend"))
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "frontend" / "public" / "demo-api"
os.environ["PATRIMOINE_DATA"] = tempfile.mkdtemp(prefix="demo-")

import pandas as pd  # noqa: E402
from demo_data import build_demo_workbook, synthetic_prices  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import db, main  # noqa: E402


def key_for(url: str) -> str:
    """Même règle que frontend/src/lib.js : chemin + paramètres triés -> nom de fichier."""
    parts = urlsplit(url)
    path = parts.path.removeprefix("/api/").replace("/", "__")
    params = sorted(parse_qsl(parts.query))
    return path + "".join(f"__{k}-{v}" for k, v in params) + ".json"


prices = synthetic_prices()
xlsx = Path(os.environ["PATRIMOINE_DATA"]) / "demo.xlsx"
build_demo_workbook(xlsx, prices)
tables, report, sha = main.read_workbook(xlsx.read_bytes(), "demo.xlsx")
rep = report.as_dict()
if not rep["ok"]:
    raise SystemExit(f"Démo invalide : {rep['erreurs'][:5]}")
db.save_import(tables, "demo.xlsx", sha, rep)
for tk, s in prices.items():
    db.save_prices(tk, pd.DataFrame({"date": s.index, "close": s.values, "close_eur": s.values}))
db.set_meta("prices_version", "demo")
db.set_meta("prices_refreshed", pd.Timestamp.now().isoformat(timespec="seconds"))

client = TestClient(main.app)
periods = ["7J", "1M", "YTD", "1A", "TOUT"]
urls = ["/api/status", "/api/goals", "/api/imports", "/api/credits", "/api/fees", "/api/diversification"]
urls += [f"/api/summary?view={v}&period={p}" for v in ("net", "brut", "financier") for p in periods]
urls += [f"/api/{e}?period={p}" for e in ("accounts", "positions", "analysis") for p in periods]
urls += ["/api/budget", "/api/conseils", "/api/economies", "/api/performance-mensuelle", "/api/abonnements", "/api/projection", "/api/strategie", "/api/poches", "/api/propositions", "/api/dividends", "/api/taxes", "/api/rebalance"]
mois = sorted({d.strftime("%Y-%m") for d in tables["mouvements"]["date"] if d})
urls += [f"/api/budget?mois={m}" for m in mois]
urls += [f"/api/bilan-mensuel?mois={m}" for m in mois] + ["/api/bilan-mensuel"]
urls += [f"/api/placements?period={p}" for p in periods]
urls += [f"/api/rebalance?versement={v}" for v in range(0, 3001, 100)]
isins = [i for i in tables["supports"]["isin"] if i]
urls += [f"/api/securities/{i}?period={p}" for i in isins for p in periods]
ids = [r["id_compte"] for r in tables["comptes"].to_dict("records")]
urls += [f"/api/accounts/{i}?period={p}" for i in ids for p in periods]

if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir(parents=True)
for u in urls:
    r = client.get(u)
    r.raise_for_status()
    (OUT / key_for(u)).write_text(json.dumps(r.json(), ensure_ascii=False), encoding="utf-8")
print(f"{len(urls)} réponses exportées dans {OUT}")
