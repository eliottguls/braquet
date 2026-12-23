"""Données de DÉMO entièrement fictives : cours simulés et classeur rempli.

Utilisé par make_demo.py (démo locale) et export_demo.py (démo GitHub Pages).
"""
from __future__ import annotations

import datetime as dt
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "templates" / "Mon patrimoine - import.xlsx"
START = dt.date(2025, 1, 2)
TICKERS = {"CW8.PA": (480.0, 0.00045, 0.009), "PAEEM.PA": (22.0, 0.0002, 0.011), "ESE.PA": (24.0, 0.0005, 0.010),
           "RDT.PA": (38.0, 0.0001, 0.008)}


def synthetic_prices(today: dt.date | None = None, seed: int = 7) -> dict[str, pd.Series]:
    """Marche aléatoire déterministe par ticker, en jours ouvrés. Cours SIMULÉS."""
    today = today or dt.date.today()
    days = pd.bdate_range(START, today)
    rng = np.random.default_rng(seed)
    out = {}
    for tk, (p0, drift, vol) in TICKERS.items():
        steps = rng.normal(drift, vol, len(days))
        out[tk] = pd.Series(p0 * np.exp(np.cumsum(steps)), index=days).round(2)
    return out


def price_on(series: pd.Series, d: dt.date) -> float:
    s = series[series.index <= pd.Timestamp(d)]
    return float(s.iloc[-1]) if len(s) else float(series.iloc[0])


def _next_row(ws) -> int:
    r = 2
    while ws.cell(row=r, column=1).value not in (None, ""):
        r += 1
    return r


def _append(wb, sheet, rows):
    ws = wb[sheet]
    r = _next_row(ws)
    for row in rows:
        for i, v in enumerate(row, start=1):
            ws.cell(row=r, column=i, value=v)
        r += 1


def build_demo_workbook(out: Path, prices: dict[str, pd.Series], today: dt.date | None = None) -> Path:
    today = today or dt.date.today()
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(TEMPLATE, out)
    wb = load_workbook(out)
    D = dt.date

    _append(wb, "Comptes", [
        ["COURANT", "Compte courant", "Banque Démo", "Compte courant", None, None, None, None, "Perso", None, None, "Immédiate", "Démo"],
        ["LIVRET_A", "Livret A", "Banque Démo", "Livret A", "Sécurité", 0, None, None, "Perso", 0.017, 22950, "Immédiate", "Démo"],
        ["PEA", "PEA", "Courtier Démo", "PEA", "Maison", 0, None, None, "Perso", None, 150000, "Quelques jours", "Démo"],
        ["CTO", "Compte-titres", "Courtier Démo", "CTO", "Retraite", 0, None, None, "Perso", None, None, "Quelques jours", "Démo"],
        ["PERCOL", "PERCOL", "Épargne salariale Démo", "PERCOL", "Retraite", 0.004, None, None, "Perso", None, None, "Bloqué", "Démo"],
        ["PRET_AUTO", "Prêt auto", "Banque Démo", "Crédit", None, None, None, None, "Perso", None, None, None, "Démo"],
    ])
    _append(wb, "Supports", [
        ["LU1681043599", "CW8.PA", "ETF MSCI World (démo)", "action", 0.0038, "Monde", "Diversifié", "Grande", "EUR", "oui"],
        ["FR0013412020", "PAEEM.PA", "ETF Émergents (démo)", "action", 0.003, "Émergents", "Diversifié", "Grande", "EUR", "oui"],
        ["FR0011550185", "ESE.PA", "ETF S&P 500 (démo)", "action", 0.0015, "États-Unis", "Diversifié", "Grande", "EUR", "oui"],
        ["XFCPE0000001", None, "FCPE Équilibre (démo)", "obligation", 0.009, "Europe", "Diversifié", None, "EUR", "non"],
        ["FR00000DEMO1", "RDT.PA", "Action Rendement (démo)", "action", None, "France", "Énergie", "Grande", "EUR", "oui"],
    ])
    ops = []
    d, i = D(2025, 1, 6), 0
    while d <= today:
        ops.append([d, "PEA", "dépôt", None, None, None, 400, None, "EUR", "Versement mensuel"])
        p = price_on(prices["CW8.PA"], d + dt.timedelta(days=1))
        q = 0.6 if i % 3 else 0.5
        ops.append([d + dt.timedelta(days=1), "PEA", "achat", "LU1681043599", q, p, round(q * p, 2), 1.0, "EUR", None])
        if i % 4 == 0:
            p2 = price_on(prices["PAEEM.PA"], d + dt.timedelta(days=2))
            ops.append([d + dt.timedelta(days=2), "PEA", "achat", "FR0013412020", 4, p2, round(4 * p2, 2), 1.0, "EUR", None])
        i += 1
        m = d.month + 1
        d = D(d.year + (m > 12), (m - 1) % 12 + 1, 6)
    for when, q, typ in ((D(2025, 6, 2), 50, "achat"), (D(2025, 11, 3), 20, "achat"), (D(2026, 3, 10), 15, "vente")):
        if when <= today:
            p = price_on(prices["ESE.PA"], when)
            ops.append([when, "CTO", typ, "FR0011550185", q, p, round(q * p, 2), 2.0, "EUR", None])
    # action fictive à dividende trimestriel : 0,55 € par action
    held = 0
    for when, q in ((D(2025, 2, 3), 40), (D(2026, 5, 4), 20)):
        if when <= today:
            p = price_on(prices["RDT.PA"], when)
            ops.append([when, "CTO", "achat", "FR00000DEMO1", q, p, round(q * p, 2), 2.0, "EUR", None])
    for y in (2025, 2026):
        for mth in (4, 7, 10):
            when = D(y, mth, 15)
            if when > today:
                continue
            held = 40 + (20 if when >= D(2026, 5, 4) else 0)
            ops.append([when, "CTO", "dividende", "FR00000DEMO1", None, None, round(held * 0.55, 2), None, "EUR", "Dividende trimestriel"])
    if D(2026, 1, 15) <= today:
        ops.append([D(2026, 1, 15), "CTO", "dividende", "FR00000DEMO1", None, None, 22.0, None, "EUR", "Dividende trimestriel"])
    if D(2026, 3, 20) <= today:
        ops.append([D(2026, 3, 20), "CTO", "dividende", "FR0011550185", None, None, 9.3, None, "EUR", None])
    if D(2026, 3, 5) <= today:
        ops += [
            [D(2026, 3, 2), "PERCOL", "dépôt", None, None, None, 1500, None, "EUR", "Versement volontaire"],
            [D(2026, 3, 2), "PERCOL", "abondement", None, None, None, 225, None, "EUR", "Abondement"],
            [D(2026, 3, 5), "PERCOL", "achat", "XFCPE0000001", 16.5, 104.3, 1720.95, None, "EUR", None],
        ]
    _append(wb, "Opérations", ops)
    sol, k = [], 0
    dd = D(2025, 1, 28)
    while dd <= today:
        sol.append([dd, "LIVRET_A", 1200 + k * 210, "Relevé (démo)"])
        sol.append([dd, "COURANT", 900 + (k % 5) * 140, "Relevé (démo)"])
        k += 1
        m = dd.month + 1
        dd = D(dd.year + (m > 12), (m - 1) % 12 + 1, 28)
    _append(wb, "Soldes", sol)
    _append(wb, "Valeurs_manuelles", [
        [D(2026, 6, 30), None, "XFCPE0000001", 106.1, "Relevé (démo)"],
        [D(2026, 11, 30), None, "XFCPE0000001", 108.4, "Relevé (démo)"],
    ])
    _append(wb, "Crédits", [["PRET_AUTO", 8000, 0.045, 48, D(2025, 9, 1), 6.5, "Voiture"]])

    # Budget : mouvements fictifs du compte courant et règles de catégorisation
    rng = np.random.default_rng(11)
    mv = []
    d0 = D(2025, 1, 1)
    month = d0
    while month <= today:
        y, mo = month.year, month.month

        def on(day):
            return D(y, mo, min(day, 28))
        mv += [[on(27), "COURANT", "VIR SALAIRE ENTREPRISE DEMO", 2450.0, None],
               [on(3), "COURANT", "PRLV LOYER AGENCE DEMO", -640.0, None],
               [on(8), "COURANT", "PRLV ENERGIE DEMO", -round(float(rng.uniform(48, 72)), 2), None],
               [on(12), "COURANT", "PRLV STREAMING VIDEO DEMO", -13.49, None],
               [on(19), "COURANT", "PRLV MUSIQUE DEMO", -10.99, None],
               [on(15), "COURANT", "PRLV FORFAIT MOBILE DEMO", -15.99, None],
               [on(6), "COURANT", "PRLV CLUB SPORT DEMO", -35.0, None],
               [on(7), "COURANT", "VIR EPARGNE VERS PEA", -400.0, "Épargne"],
               [on(2), "COURANT", "CB TRAIN ABONNEMENT", -24.0, None]]
        for wk in (4, 11, 18, 25):
            mv.append([on(wk), "COURANT", "CB SUPERMARCHE DEMO", -round(float(rng.uniform(35, 110)), 2), None])
        for dd in rng.choice(range(1, 28), size=3, replace=False):
            mv.append([on(int(dd)), "COURANT", "CB RESTAURANT DEMO", -round(float(rng.uniform(14, 48)), 2), None])
        for dd in (9, 23):
            mv.append([on(dd), "COURANT", "CB STATION CARBURANT DEMO", -round(float(rng.uniform(45, 70)), 2), None])
        if mo in (3, 9):
            mv.append([on(14), "COURANT", "CB MAGASIN VELO DEMO", -round(float(rng.uniform(60, 180)), 2), None])
        month = D(y + (mo == 12), mo % 12 + 1, 1)
    mv = [m for m in mv if m[0] <= today]
    _append(wb, "Mouvements", mv)
    _append(wb, "Règles", [
        ["salaire", "Revenus", "Salaire"], ["loyer", "Logement", "Loyer"], ["energie", "Logement", "Énergie"],
        ["streaming", "Loisirs", "Streaming"], ["musique", "Loisirs", "Streaming"], ["forfait mobile", "Abonnements", "Téléphone"],
        ["club sport", "Sport", "Club"], ["magasin velo", "Sport", "Matériel"], ["train", "Transport", "Train"],
        ["carburant", "Transport", "Carburant"], ["supermarche", "Alimentation", "Courses"], ["restaurant", "Alimentation", "Restaurants"],
    ])

    _append(wb, "Allocation_cible", [["Actions", 0.6], ["Obligations", 0.1], ["Livrets", 0.2], ["Liquidités", 0.1]])

    # Hypothèses : valeurs fictives, écrites en dur (pas de formule à recalculer)
    ws = wb["Hypothèses"]
    demo_hyp = {"solde_mensuel_prevu": 1000, "epargne_voiture_budget": 200, "depenses_mensuelles": 1900,
                "mois_securite": 3, "indice_reference": "CW8.PA", "volatilite_actions": 0.15,
                "taux_retrait": 0.04}
    for r in range(2, ws.max_row + 1):
        key = ws.cell(row=r, column=1).value
        if key in demo_hyp:
            ws.cell(row=r, column=3, value=demo_hyp[key])
    # Objectifs : cibles fictives, versements en valeurs
    ws = wb["Objectifs"]
    goals = {
        "Sécurité": (5700, None, 0.2, 0, 200, 0.017),
        "Voiture": (10000, D(2029, 6, 30), 0, 200, 200, 0.017),
        "Maison": (35000, D(2032, 12, 31), 0.4, 0, 400, 0.03),
        "Retraite": (150000, D(2065, 1, 1), 0.25, 0, 250, 0.05),
        "Plaisir": (2500, D(2027, 9, 30), 0.15, 0, 150, 0.017),
    }
    for r in range(2, 7):
        poche = ws.cell(row=r, column=1).value
        if poche in goals:
            cible, date_c, part, fixe, vers, rdt = goals[poche]
            for col, v in zip(range(3, 9), (cible, date_c, part, fixe, vers, rdt)):
                ws.cell(row=r, column=col, value=v)
    ws.cell(row=7, column=1, value=None)
    for col in range(1, 12):
        ws.cell(row=7, column=col, value=None)
    wb.save(out)
    return out
