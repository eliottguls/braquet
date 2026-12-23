"""API locale de l'app patrimoine. Lancement : uvicorn app.main:app --port 8765"""
from __future__ import annotations

import datetime as dt
import json
import math
import mimetypes
import re
import threading
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db, prices
from .engine import Engine, PERIODS
from . import acces, banque, releves
from .importer import read_workbook

ROOT = db.ROOT
mimetypes.add_type("application/manifest+json", ".webmanifest")
TEMPLATE = ROOT / "templates" / "Braquet - import.xlsx"
DIST = ROOT / "frontend" / "dist"

def _clean(o):
    """Remplace NaN et infinis par null, convertit les types numpy/pandas."""
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, float):
        return None if math.isnan(o) or math.isinf(o) else o
    if hasattr(o, "item") and not isinstance(o, (str, bytes)):
        try:
            return _clean(o.item())
        except (ValueError, AttributeError):
            pass
    if isinstance(o, (dt.date, dt.datetime)):
        return o.isoformat()
    return o


class CleanJSON(JSONResponse):
    def render(self, content) -> bytes:
        return json.dumps(_clean(content), ensure_ascii=False, separators=(",", ":")).encode("utf-8")


app = FastAPI(title="Braquet", docs_url="/api/docs", openapi_url="/api/openapi.json",
              default_response_class=CleanJSON)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])

_cache: dict = {"key": None, "engine": None}
_lock = threading.Lock()


def engine() -> Engine:
    key = db.data_version()
    with _lock:
        if _cache["key"] != key or _cache["engine"] is None:
            _cache["engine"] = Engine(db.load_tables(), db.load_prices())
            _cache["key"] = key
        return _cache["engine"]


def _period(p: str | None) -> str:
    p = (p or "TOUT").upper()
    if p not in PERIODS:
        raise HTTPException(400, f"Période inconnue : {p}")
    return p


def releves_dir() -> Path:
    """Dossier « Relevés » à côté du classeur retenu, sinon data/releves."""
    p = db.read_settings().get("excel_path")
    return Path(p).parent / "Relevés" if p else db.DATA_DIR / "releves"


def _do_import(content: bytes, filename: str, auto_prices: bool = True) -> dict:
    tables, report, sha = read_workbook(content, filename, releves_dir())
    rep = report.as_dict()
    import_id = db.save_import(tables, filename, sha, rep)
    rep["import_id"] = import_id
    if rep["ok"] and auto_prices:
        try:
            ind = Engine(tables).hyp_str("indice_reference")
            rep["cours"] = prices.refresh(tables, ind)
        except Exception as exc:  # pas de réseau : l'import reste valide
            rep["cours"] = {"ok": [], "erreurs": [{"ticker": "*", "message": str(exc)[:200]}]}
    return rep


@app.get("/api/status")
def status():
    e = engine()
    return {"donnees": e.has_data, "dernier_import": db.last_ok_import(),
            "cours_mis_a_jour": db.get_meta("prices_refreshed"),
            "comptes": len(e.accounts), "fichier_excel": db.read_settings().get("excel_path"),
            "debut": e.start.date().isoformat(), "aujourdhui": e.today.date().isoformat()}


@app.post("/api/import")
async def import_file(file: UploadFile = File(...)):
    content = await file.read()
    return _do_import(content, file.filename or "import.xlsx")


class PathBody(BaseModel):
    path: str


@app.post("/api/import/path")
def import_path(body: PathBody):
    p = Path(body.path.strip().strip('"'))
    if not p.exists() or p.suffix.lower() not in (".xlsx", ".xlsm"):
        raise HTTPException(400, "Fichier introuvable ou pas au format .xlsx.")
    s = db.read_settings()
    s["excel_path"] = str(p)
    db.write_settings(s)
    return _do_import(p.read_bytes(), p.name)


@app.post("/api/import/reload")
def import_reload():
    p = db.read_settings().get("excel_path")
    if not p or not Path(p).exists():
        raise HTTPException(400, "Aucun fichier Excel enregistré : importe-le d'abord par son chemin.")
    return _do_import(Path(p).read_bytes(), Path(p).name)


@app.get("/api/releves")
def releves_list():
    folder = releves_dir()
    files = [{k: v for k, v in f.items() if k != "_res"} for f in releves.scan(folder)]
    return {"dossier": str(folder), "existe": folder.is_dir(), "fichiers": files,
            "comptes": sorted(engine().accounts)}


@app.post("/api/releves")
async def releves_add(compte: str = Form(...), file: UploadFile = File(...)):
    e = engine()
    if compte not in e.accounts:
        raise HTTPException(400, "Compte inconnu : choisis un id_compte de l'onglet Comptes.")
    name = Path(file.filename or "releve.csv").name
    if not name.lower().endswith(".csv"):
        raise HTTPException(400, "Seuls les fichiers .csv sont acceptés.")
    content = await file.read()
    if len(content) > releves.MAX_BYTES:
        raise HTTPException(400, "Fichier trop gros (plus de 5 Mo).")
    res = releves.parse_csv(content)
    if not res["genre"]:
        raise HTTPException(400, "Relevé illisible : " + "; ".join(res["avertissements"][:2]))
    safe = "".join(ch for ch in name if ch.isalnum() or ch in " ._-()") or "releve.csv"
    target = releves_dir() / compte
    target.mkdir(parents=True, exist_ok=True)
    (target / safe).write_bytes(content)
    out = {"fichier": safe, "genre": res["genre"], "lignes": len(res["lignes"]), "avertissements": res["avertissements"][:5]}
    p = db.read_settings().get("excel_path")
    if p and Path(p).exists():
        out["import"] = _do_import(Path(p).read_bytes(), Path(p).name, auto_prices=False)
    else:
        out["message"] = "Relevé enregistré : réimporte ton classeur pour l'ajouter."
    return out


@app.get("/api/acces")
def acces_status():
    """État de Tailscale et adresse à ouvrir sur le téléphone."""
    return acces.status()


# ------------------------------------------------------------------ connexion bancaire (Enable Banking)
def _bank_cfg() -> dict:
    return db.read_settings().get("banque") or {}


def _bank_save(cfg: dict) -> None:
    s = db.read_settings()
    s["banque"] = cfg
    db.write_settings(s)


def _bank_client(cfg: dict) -> banque.Client:
    if not cfg.get("app_id"):
        raise HTTPException(400, "Renseigne d'abord l'identifiant de ton appli Enable Banking.")
    k = banque.key_path(db.DATA_DIR, cfg.get("app_id"))
    if not k:
        raise HTTPException(400, f"Clé privée introuvable : copie le fichier .pem dans {db.DATA_DIR}.")
    return banque.Client(cfg["app_id"], k)


def _bank_call(fn):
    try:
        return fn()
    except banque.BanqueError as exc:
        raise HTTPException(502, str(exc)) from exc


@app.get("/api/banque")
def bank_status():
    cfg = _bank_cfg()
    k = banque.key_path(db.DATA_DIR, cfg.get("app_id"))
    now = dt.datetime.now(dt.timezone.utc)
    sessions = []
    for x in cfg.get("sessions", []):
        vu = x.get("valide_jusqu_au")
        try:
            days = (dt.datetime.fromisoformat(vu.replace("Z", "+00:00")) - now).days if vu else None
        except ValueError:
            days = None
        sessions.append({**x, "jours_restants": days})
    return {"app_id": cfg.get("app_id"), "cle_trouvee": bool(k), "dossier_cle": str(db.DATA_DIR),
            "redirect_url": cfg.get("redirect_url") or banque.DEFAULT_REDIRECT,
            "sessions": sessions, "comptes_braquet": sorted(engine().accounts)}


class BankConfig(BaseModel):
    app_id: str
    redirect_url: str | None = None


@app.post("/api/banque/config")
def bank_config(body: BankConfig):
    app_id = body.app_id.strip()
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", app_id):
        raise HTTPException(400, "Identifiant attendu au format 12345678-abcd-…")
    cfg = _bank_cfg()
    cfg["app_id"] = app_id.lower()
    if body.redirect_url:
        if not body.redirect_url.startswith("https://"):
            raise HTTPException(400, "L'adresse de retour doit commencer par https://")
        cfg["redirect_url"] = body.redirect_url.strip()
    _bank_save(cfg)
    return bank_status()


@app.get("/api/banque/banques")
def bank_list(pays: str = "FR"):
    cfg = _bank_cfg()
    return _bank_call(lambda: banque.list_banks(_bank_client(cfg), pays.upper()[:2]))


class BankStart(BaseModel):
    banque: str
    pays: str = "FR"
    retour: str


@app.post("/api/banque/connexion")
def bank_start(body: BankStart):
    cfg = _bank_cfg()
    url = _bank_call(lambda: banque.start_auth(_bank_client(cfg), cfg, body.banque, body.pays.upper()[:2], body.retour))
    _bank_save(cfg)
    return {"url": url}


class BankReturn(BaseModel):
    code: str
    state: str


@app.post("/api/banque/session")
def bank_finish(body: BankReturn):
    cfg = _bank_cfg()
    sess = _bank_call(lambda: banque.finish_auth(_bank_client(cfg), cfg, body.code, body.state))
    _bank_save(cfg)
    return sess


class BankMap(BaseModel):
    uid: str
    id_compte: str | None = None


@app.post("/api/banque/comptes")
def bank_map(body: BankMap):
    cfg = _bank_cfg()
    if body.id_compte and body.id_compte not in engine().accounts:
        raise HTTPException(400, "Compte inconnu : choisis un id_compte de l'onglet Comptes.")
    for sess in cfg.get("sessions", []):
        for acc in sess.get("comptes", []):
            if acc["uid"] == body.uid:
                acc["id_compte"] = body.id_compte or None
    _bank_save(cfg)
    return bank_status()


def _bank_sync() -> dict:
    cfg = _bank_cfg()
    res = _bank_call(lambda: banque.sync(_bank_client(cfg), cfg, releves_dir()))
    cfg["dernier_synchro"] = dt.datetime.now().isoformat(timespec="seconds")
    _bank_save(cfg)
    p = db.read_settings().get("excel_path")
    if p and Path(p).exists():
        res["import"] = _do_import(Path(p).read_bytes(), Path(p).name, auto_prices=False)
    return res


@app.post("/api/banque/synchro")
def bank_sync():
    return _bank_sync()


@app.delete("/api/banque/sessions/{session_id}")
def bank_forget(session_id: str):
    cfg = _bank_cfg()
    if cfg.get("app_id") and banque.key_path(db.DATA_DIR, cfg.get("app_id")):
        try:  # révoque aussi l'accès chez Enable Banking
            _bank_client(cfg).request("DELETE", f"/sessions/{session_id}")
        except banque.BanqueError:
            pass
    cfg["sessions"] = [x for x in cfg.get("sessions", []) if x.get("session_id") != session_id]
    _bank_save(cfg)
    return bank_status()


@app.on_event("startup")
def _auto_bank_sync():
    """Au lancement, synchronise en arrière-plan si la dernière synchro date de plus de 6 heures."""
    cfg = _bank_cfg()
    last = cfg.get("dernier_synchro")
    if not cfg.get("sessions") or (last and dt.datetime.fromisoformat(last) > dt.datetime.now() - dt.timedelta(hours=6)):
        return

    def run():
        try:
            _bank_sync()
        except Exception:  # pas de réseau, clé absente… : l'app reste utilisable
            pass
    threading.Thread(target=run, daemon=True).start()


@app.get("/api/imports")
def imports():
    return db.imports_history()


@app.post("/api/prices/refresh")
def refresh_prices():
    tables = db.load_tables()
    return prices.refresh(tables, Engine(tables).hyp_str("indice_reference"))


@app.get("/api/summary")
def summary(view: str = "net", period: str = "TOUT"):
    if view not in ("brut", "net", "financier"):
        raise HTTPException(400, "Vue inconnue.")
    return engine().summary(view, _period(period))


@app.get("/api/accounts")
def accounts(period: str = "TOUT"):
    return engine().accounts_list(_period(period))


@app.get("/api/accounts/{account_id}")
def account(account_id: str, period: str = "TOUT"):
    d = engine().account_detail(account_id, _period(period))
    if d is None:
        raise HTTPException(404, "Compte inconnu.")
    return d


@app.get("/api/positions")
def positions(period: str = "TOUT"):
    return engine().positions(_period(period))


@app.get("/api/securities/{isin}")
def security(isin: str, period: str = "1A"):
    r = engine().security(isin, _period(period))
    if r is None:
        raise HTTPException(404, "Titre inconnu.")
    return r


@app.get("/api/goals")
def goals():
    return engine().goals()


@app.get("/api/analysis")
def analysis(period: str = "TOUT"):
    return engine().analysis(_period(period))


@app.get("/api/fees")
def fees():
    return engine().fees()


@app.get("/api/diversification")
def diversification():
    return engine().diversification()


@app.get("/api/budget")
def budget(mois: str | None = None):
    return engine().budget(mois)


@app.get("/api/simulation")
def simulation(versement: float | None = None, rendement: float | None = None, volatilite: float | None = None):
    def pct(x):
        return None if x is None else x / 100
    if versement is not None and not (0 <= versement <= 100000):
        raise HTTPException(400, "Versement hors limites.")
    return engine().simulation(versement, pct(rendement), pct(volatilite))


@app.get("/api/dividends")
def dividends():
    return engine().dividends()


@app.get("/api/taxes")
def taxes():
    return engine().taxes()


@app.get("/api/rebalance")
def rebalance(versement: float | None = None):
    if versement is not None and not (0 <= versement <= 1000000):
        raise HTTPException(400, "Versement hors limites.")
    return engine().rebalance(versement)


@app.get("/api/credits")
def credits():
    return engine().credits()


@app.get("/api/template")
def template():
    if not TEMPLATE.exists():
        raise HTTPException(404, "Modèle introuvable.")
    return FileResponse(TEMPLATE, filename=TEMPLATE.name)


if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        f = DIST / full_path
        if full_path and f.is_file():
            return FileResponse(f)
        return FileResponse(DIST / "index.html")
