"""Récupération des cours en ligne (Yahoo Finance). Seuls les tickers quittent le PC."""
from __future__ import annotations

import datetime as dt

import pandas as pd

from . import db


def _history(ticker: str, start: dt.date) -> pd.Series:
    import yfinance as yf  # import tardif : l'app fonctionne sans réseau
    t = yf.Ticker(ticker)
    h = t.history(start=start.isoformat(), auto_adjust=False, actions=False)
    if h is None or not len(h) or "Close" not in h:
        return pd.Series(dtype=float)
    s = h["Close"].dropna()
    s.index = pd.to_datetime(s.index).tz_localize(None).normalize()
    return _fill_recent(t, s[~s.index.duplicated(keep="last")])


def _fill_recent(t, daily: pd.Series) -> pd.Series:
    """Yahoo laisse parfois vides les derniers jours des ETF : complète avec les cours horaires, puis le dernier cours connu."""
    today = pd.Timestamp(dt.date.today())
    if len(daily) and daily.index[-1] >= today:
        return daily
    try:
        h = t.history(period="1mo", interval="1h", auto_adjust=False, actions=False)["Close"].dropna()
        h.index = pd.to_datetime(h.index).tz_localize(None).normalize()
        recent = h.groupby(level=0).last()
        meta = getattr(t, "history_metadata", None) or {}
        px, ts = meta.get("regularMarketPrice"), meta.get("regularMarketTime")
        if px and ts:
            day = pd.Timestamp(ts, unit="s", tz="UTC") if isinstance(ts, (int, float)) else pd.Timestamp(ts)
            if day.tzinfo:
                day = day.tz_convert(meta.get("exchangeTimezoneName") or "Europe/Paris").tz_localize(None)
            recent.loc[day.normalize()] = float(px)
        return pd.concat([daily, recent[~recent.index.isin(daily.index)]]).sort_index()
    except Exception:  # cours horaires indisponibles : on garde les cours quotidiens
        return daily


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
