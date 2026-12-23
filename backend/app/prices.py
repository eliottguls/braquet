"""Récupération des cours en ligne (Yahoo Finance). Seuls les tickers quittent le PC."""
from __future__ import annotations

import datetime as dt

import pandas as pd

from . import db


def _history(ticker: str, start: dt.date) -> pd.Series:
    import yfinance as yf  # import tardif : l'app fonctionne sans réseau
    h = yf.Ticker(ticker).history(start=start.isoformat(), auto_adjust=False, actions=False)
    if h is None or not len(h) or "Close" not in h:
        return pd.Series(dtype=float)
    s = h["Close"].dropna()
    s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
    return s[~s.index.duplicated(keep="last")]


def refresh(tables: dict[str, pd.DataFrame], indice: str | None) -> dict:
    sup = tables.get("supports", pd.DataFrame())
    ops = tables.get("operations", pd.DataFrame())
    first = min([d for d in ops["date"] if d] or [dt.date.today()]) if len(ops) else dt.date.today()
    start = first - dt.timedelta(days=10)
    wanted: dict[str, str] = {}
    for r in sup.to_dict("records"):
        tk = (r.get("ticker") or "").strip()
        if tk and (r.get("cours_auto") or "oui").strip().lower() != "non":
            wanted[tk] = (r.get("devise") or "EUR").strip().upper()
    if indice:
        wanted.setdefault(indice, "EUR")
    report = {"ok": [], "erreurs": []}
    fx_cache: dict[str, pd.Series] = {}
    for tk, cur in wanted.items():
        try:
            s = _history(tk, start)
            if not len(s):
                report["erreurs"].append({"ticker": tk, "message": "Aucun cours renvoyé (ticker inconnu ?)."})
                continue
            eur = s
            if cur not in ("EUR", ""):
                if cur not in fx_cache:
                    fx_cache[cur] = _history(f"{cur}EUR=X", start)
                fx = fx_cache[cur].reindex(s.index.union(fx_cache[cur].index)).sort_index().ffill().reindex(s.index)
                eur = s * fx
            frame = pd.DataFrame({"date": s.index, "close": s.values, "close_eur": eur.values}).dropna()
            n = db.save_prices(tk, frame)
            report["ok"].append({"ticker": tk, "cours": n, "dernier": round(float(frame["close_eur"].iloc[-1]), 4),
                                 "date": frame["date"].iloc[-1].date().isoformat()})
        except Exception as exc:  # réseau coupé, ticker invalide…
            report["erreurs"].append({"ticker": tk, "message": str(exc)[:200]})
    if report["ok"]:
        db.set_meta("prices_version", dt.datetime.now().isoformat())
        db.set_meta("prices_refreshed", dt.datetime.now().isoformat(timespec="seconds"))
    return report
