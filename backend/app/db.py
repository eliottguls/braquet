"""Stockage local DuckDB : données importées, historique des imports, cache des cours."""
from __future__ import annotations

import datetime as dt
import json
import os
import threading
from pathlib import Path

import duckdb
import pandas as pd

from .importer import SPECS, DATE, NUM, PCT, INT

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("PATRIMOINE_DATA", ROOT / "data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "patrimoine.duckdb"
SETTINGS_PATH = DATA_DIR / "settings.json"

_lock = threading.RLock()
_con: duckdb.DuckDBPyConnection | None = None


def con() -> duckdb.DuckDBPyConnection:
    global _con
    if _con is None:
        _con = duckdb.connect(str(DB_PATH))
        _init(_con)
    return _con


def _init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS imports (
        id INTEGER, ts TIMESTAMP, fichier VARCHAR, sha256 VARCHAR, ok BOOLEAN,
        rapport VARCHAR)""")
    c.execute("""CREATE TABLE IF NOT EXISTS prices (
        ticker VARCHAR, date DATE, close DOUBLE, close_eur DOUBLE)""")
    c.execute("""CREATE TABLE IF NOT EXISTS meta (k VARCHAR, v VARCHAR)""")
    for key, spec in SPECS.items():
        cols = ", ".join(f'"{name}" {_sqltype(typ)}' for name, _a, typ, _r in spec["cols"])
        c.execute(f'CREATE TABLE IF NOT EXISTS "t_{key}" ({cols})')
        # base créée par une version plus ancienne : on ajoute les colonnes apparues depuis
        have = {r[0] for r in c.execute(f'DESCRIBE "t_{key}"').fetchall()}
        for name, _a, typ, _r in spec["cols"]:
            if name not in have:
                c.execute(f'ALTER TABLE "t_{key}" ADD COLUMN "{name}" {_sqltype(typ)}')


def _sqltype(typ):
    return {DATE: "DATE", NUM: "DOUBLE", PCT: "DOUBLE", INT: "INTEGER"}.get(typ, "VARCHAR")


def _frame_for(key: str, df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame()
    for name, _a, typ, _r in SPECS[key]["cols"]:
        s = df[name] if name in df else pd.Series([None] * len(df))
        if typ == DATE:
            out[name] = pd.to_datetime(s, errors="coerce")
        elif typ in (NUM, PCT):
            out[name] = pd.to_numeric(s, errors="coerce").astype("float64")
        elif typ == INT:
            out[name] = pd.to_numeric(s, errors="coerce").astype("Int64")
        else:
            out[name] = s.map(lambda v: None if v is None else str(v)).astype(object)
    return out


def save_import(tables: dict[str, pd.DataFrame], filename: str, sha: str, report: dict) -> int:
    with _lock:
        c = con()
        new_id = (c.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM imports").fetchone()[0])
        c.execute("BEGIN")
        try:
            if report["ok"]:
                for key in SPECS:
                    frame = _frame_for(key, tables.get(key, pd.DataFrame()))
                    c.register("tmp_frame", frame)
                    c.execute(f'DELETE FROM "t_{key}"')
                    names = ", ".join(f'"{n}"' for n in frame.columns)
                    c.execute(f'INSERT INTO "t_{key}" ({names}) SELECT {names} FROM tmp_frame')
                    c.unregister("tmp_frame")
            c.execute("INSERT INTO imports VALUES (?, ?, ?, ?, ?, ?)",
                      [new_id, dt.datetime.now(), filename, sha, report["ok"],
                       json.dumps(report, default=str, ensure_ascii=False)])
            c.execute("COMMIT")
        except Exception:
            c.execute("ROLLBACK")
            raise
        return new_id


def load_tables() -> dict[str, pd.DataFrame]:
    with _lock:
        c = con()
        out = {}
        for key in SPECS:
            df = c.execute(f'SELECT * FROM "t_{key}"').df()
            for name, _a, typ, _r in SPECS[key]["cols"]:
                if name not in df:
                    continue
                if typ == DATE:
                    df[name] = pd.to_datetime(df[name]).dt.date
                    df[name] = df[name].astype(object).where(df[name].notna(), None)
                elif typ not in (NUM, PCT, INT):
                    df[name] = df[name].astype(object).where(df[name].notna(), None)
            df["_ligne"] = range(2, len(df) + 2)
            out[key] = df
        return out


def imports_history(limit: int = 30) -> list[dict]:
    with _lock:
        rows = con().execute(
            "SELECT id, ts, fichier, sha256, ok, rapport FROM imports ORDER BY id DESC LIMIT ?",
            [limit]).fetchall()
    out = []
    for i, ts, f, sha, ok, rapport in rows:
        r = json.loads(rapport) if rapport else {}
        out.append({"id": i, "date": ts.isoformat(timespec="seconds"), "fichier": f, "ok": ok,
                    "erreurs": len(r.get("erreurs", [])), "avertissements": len(r.get("avertissements", [])),
                    "lignes": r.get("lignes", {}), "sha256": sha[:12]})
    return out


def last_ok_import() -> dict | None:
    with _lock:
        row = con().execute(
            "SELECT id, ts, fichier FROM imports WHERE ok ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        return None
    return {"id": row[0], "date": row[1].isoformat(timespec="seconds"), "fichier": row[2]}


def save_prices(ticker: str, frame: pd.DataFrame) -> int:
    """frame : colonnes date, close, close_eur. Remplace l'historique du ticker."""
    with _lock:
        c = con()
        c.execute("DELETE FROM prices WHERE ticker = ?", [ticker])
        f = frame.copy()
        f.insert(0, "ticker", ticker)
        f["date"] = pd.to_datetime(f["date"])
        c.register("tmp_prices", f[["ticker", "date", "close", "close_eur"]])
        c.execute("INSERT INTO prices SELECT ticker, CAST(date AS DATE), close, close_eur FROM tmp_prices")
        c.unregister("tmp_prices")
        return len(f)


def load_prices() -> pd.DataFrame:
    with _lock:
        df = con().execute("SELECT ticker, date, close_eur FROM prices ORDER BY ticker, date").df()
    if len(df):
        df["date"] = pd.to_datetime(df["date"])
    return df


def set_meta(k: str, v: str) -> None:
    with _lock:
        c = con()
        c.execute("DELETE FROM meta WHERE k = ?", [k])
        c.execute("INSERT INTO meta VALUES (?, ?)", [k, v])


def get_meta(k: str) -> str | None:
    with _lock:
        row = con().execute("SELECT v FROM meta WHERE k = ?", [k]).fetchone()
    return row[0] if row else None


def data_version() -> str:
    """Change à chaque import réussi ou mise à jour des cours : sert de clé de cache."""
    imp = last_ok_import()
    return f"{imp['id'] if imp else 0}:{get_meta('prices_version') or 0}"


def read_settings() -> dict:
    if SETTINGS_PATH.exists():
        try:
            return json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return {}
    return {}


def write_settings(s: dict) -> None:
    SETTINGS_PATH.write_text(json.dumps(s, ensure_ascii=False, indent=2), encoding="utf-8")
