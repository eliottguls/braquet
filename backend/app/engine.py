"""Moteur de calcul : valeurs quotidiennes, positions, performance, objectifs, crédits.

Tout part des tables importées de l'Excel et du cache des cours.
Conventions :
- montants des Opérations toujours positifs, le type donne le sens ;
- PRU au coût moyen pondéré, frais d'achat inclus ;
- si les achats d'un compte dépassent ses liquidités, la différence est comptée
  comme un versement implicite (on ne saisit souvent que ses achats) ;
- l'abondement est un gain, pas un versement personnel.
"""
from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

CATEGORY_OF_TYPE = {
    "Livret A": "Livrets", "LDDS": "Livrets", "LEP": "Livrets", "Livret Jeune": "Livrets",
    "PEL": "Livrets", "Compte courant": "Comptes bancaires",
    "PEA": "Comptes d'investissement", "CTO": "Comptes d'investissement",
    "Assurance-vie": "Assurance-vie",
    "PER": "Épargne retraite et salariale", "PERCOL": "Épargne retraite et salariale",
    "PEE": "Épargne retraite et salariale",
    "Crypto": "Crypto", "Immobilier": "Immobilier", "Crédit": "Crédits",
}
CATEGORY_ORDER = ["Comptes bancaires", "Livrets", "Comptes d'investissement", "Assurance-vie",
                  "Épargne retraite et salariale", "Crypto", "Immobilier", "Autres", "Crédits"]
FINANCIAL_TYPES = {"PEA", "CTO", "Assurance-vie", "PER", "PERCOL", "PEE", "Crypto"}
CASH_IS_LIQUID = {"PEA", "CTO", "Crypto"}
CLASS_LABEL = {"action": "Actions", "obligation": "Obligations", "monétaire": "Monétaire",
               "fonds euros": "Fonds euros", "crypto": "Crypto", "or": "Or",
               "immobilier": "Immobilier"}
OP_ORDER = {"dépôt": 0, "abondement": 1, "intérêts": 2, "dividende": 3, "vente": 4,
            "achat": 5, "retrait": 6, "frais": 7}
PERIODS = ["7J", "1M", "YTD", "1A", "TOUT"]


def default_class(acc_type: str) -> str:
    if acc_type in ("Livret A", "LDDS", "LEP", "Livret Jeune", "PEL"):
        return "Livrets"
    if acc_type == "Compte courant":
        return "Liquidités"
    if acc_type == "Immobilier":
        return "Immobilier"
    if acc_type == "Crypto":
        return "Crypto"
    return "Non détaillé"


def _r(x, n=2):
    if x is None:
        return None
    try:
        if math.isnan(x) or math.isinf(x):
            return None
    except TypeError:
        return None
    return round(float(x), n)


def xirr(flows: list[tuple[pd.Timestamp, float]]) -> float | None:
    """Taux de rendement interne annualisé (convention : versements négatifs)."""
    flows = [(d, a) for d, a in flows if abs(a) > 1e-9]
    if len(flows) < 2 or not any(a > 0 for _, a in flows) or not any(a < 0 for _, a in flows):
        return None
    d0 = min(d for d, _ in flows)
    span = (max(d for d, _ in flows) - d0).days
    if span < 1:
        return None

    def npv(r):
        return sum(a / (1 + r) ** ((d - d0).days / 365.0) for d, a in flows)

    lo, hi = -0.99, 10.0
    f_lo, f_hi = npv(lo), npv(hi)
    if f_lo * f_hi > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        f_mid = npv(mid)
        if abs(f_mid) < 1e-7:
            break
        if f_lo * f_mid < 0:
            hi, f_hi = mid, f_mid
        else:
            lo, f_lo = mid, f_mid
    return (lo + hi) / 2


def credit_crd(montant: float, taux: float, n: int, start: dt.date, d: pd.Timestamp) -> float:
    """Capital restant dû après les mensualités échues à la date d (prêt amortissable)."""
    start_ts = pd.Timestamp(start)
    if d < start_ts:
        return 0.0
    k = (d.year - start_ts.year) * 12 + (d.month - start_ts.month) - (1 if d.day < start_ts.day else 0)
    k = max(0, min(int(n), k))
    r = (taux or 0) / 12
    if r == 0:
        return montant * (1 - k / n)
    annuity = montant * r / (1 - (1 + r) ** -n)
    return montant * (1 + r) ** k - annuity * ((1 + r) ** k - 1) / r


def credit_schedule(montant: float, taux: float, n: int, start: dt.date) -> list[dict]:
    r = (taux or 0) / 12
    annuity = montant / n if r == 0 else montant * r / (1 - (1 + r) ** -n)
    crd = montant
    rows = []
    for i in range(1, int(n) + 1):
        interest = crd * r
        principal = annuity - interest
        crd = max(0.0, crd - principal)
        due = (pd.Timestamp(start) + pd.DateOffset(months=i)).date()
        rows.append({"n": i, "date": due.isoformat(), "mensualite": _r(annuity),
                     "interets": _r(interest), "capital": _r(principal), "crd": _r(crd)})
    return rows


@dataclass
class Account:
    id: str
    nom: str
    type: str
    poche: str | None
    etablissement: str | None
    info: dict
    kind: str = "vide"                      # operations | soldes | manuel | credit | vide
    value: pd.Series | None = None          # valeur quotidienne (négative pour un crédit)
    ext_flows: pd.Series | None = None      # versements nets externes par jour
    cash: pd.Series | None = None
    qty: pd.DataFrame | None = None         # quantités par ISIN et par jour
    manual_active: pd.Series | None = None  # True les jours où une valeur manuelle prime
    positions: dict = field(default_factory=dict)   # isin -> {qty, cost}
    realized: float = 0.0
    dividends: float = 0.0
    fees: float = 0.0
    abondement: float = 0.0
    implicit_deposits: float = 0.0
    ops: list = field(default_factory=list)

    @property
    def category(self) -> str:
        return CATEGORY_OF_TYPE.get(self.type, "Autres")

    @property
    def is_liability(self) -> bool:
        return self.type == "Crédit"


class Engine:
    def __init__(self, tables: dict[str, pd.DataFrame], prices: pd.DataFrame | None = None,
                 today: dt.date | None = None):
        self.today = pd.Timestamp(today or dt.date.today()).normalize()
        self.t = tables
        self.prices = prices if prices is not None else pd.DataFrame(columns=["ticker", "date", "close_eur"])
        self.warnings: list[str] = []
        hyp = tables.get("hypotheses", pd.DataFrame(columns=["cle", "valeur"]))
        self.hyp = {str(k): v for k, v in zip(hyp["cle"], hyp["valeur"]) if k}
        sup = tables.get("supports", pd.DataFrame(columns=["isin"]))
        self.supports = {r["isin"]: r for r in sup.to_dict("records") if r.get("isin")}
        self._build()

    # ------------------------------------------------------------------ helpers
    def hyp_num(self, key: str, default: float | None = None) -> float | None:
        v = self.hyp.get(key)
        try:
            return float(v) if v is not None and str(v).strip() != "" else default
        except (TypeError, ValueError):
            return default

    def hyp_str(self, key: str, default: str | None = None) -> str | None:
        v = self.hyp.get(key)
        return str(v).strip() if v is not None and str(v).strip() else default

    @property
    def has_data(self) -> bool:
        return len(self.accounts) > 0

    def classe_of(self, isin: str) -> str:
        s = self.supports.get(isin) or {}
        return CLASS_LABEL.get((s.get("classe") or "").strip(), "Autres")

    # ------------------------------------------------------------------ build
    def _build(self):
        t = self.t
        comptes = t.get("comptes", pd.DataFrame())
        ops = t.get("operations", pd.DataFrame())
        soldes = t.get("soldes", pd.DataFrame())
        vm = t.get("valeurs_manuelles", pd.DataFrame())
        credits = t.get("credits", pd.DataFrame())

        dates = []
        for df, col in ((ops, "date"), (soldes, "date"), (vm, "date"), (credits, "date_debut")):
            if len(df):
                dates += [d for d in df[col] if d is not None]
        start = pd.Timestamp(min(dates)) if dates else self.today
        start = min(start, self.today)
        self.days = pd.date_range(start, self.today, freq="D")
        self.start = self.days[0]

        self._build_prices(ops, vm)

        self.accounts: dict[str, Account] = {}
        for r in comptes.to_dict("records"):
            if not r.get("id_compte"):
                continue
            a = Account(id=r["id_compte"], nom=r.get("nom") or r["id_compte"], type=r.get("type") or "",
                        poche=r.get("poche"), etablissement=r.get("etablissement"),
                        info={k: (v.isoformat() if isinstance(v, dt.date) else v) for k, v in r.items()
                              if not str(k).startswith("_")})
            self.accounts[a.id] = a

        zeros = pd.Series(0.0, index=self.days)
        for a in self.accounts.values():
            a_ops = ops[ops["id_compte"] == a.id] if len(ops) else ops
            a_sol = soldes[soldes["id_compte"] == a.id] if len(soldes) else soldes
            a_vm = vm[(vm["id_compte"] == a.id) & (vm["isin"].isna() | (vm["isin"] == ""))] if len(vm) else vm
            a_cr = credits[credits["id_compte"] == a.id] if len(credits) else credits
            a.ext_flows = zeros.copy()
            if a.is_liability:
                self._build_credit(a, a_cr, a_sol)
            elif len(a_ops):
                self._build_ops(a, a_ops, a_vm)
            elif len(a_sol):
                a.kind = "soldes"
                s = pd.Series({pd.Timestamp(d): v for d, v in zip(a_sol["date"], a_sol["solde"])})
                s = s.groupby(level=0).last()
                a.value = s.reindex(self.days.union(s.index)).sort_index().ffill().reindex(self.days).fillna(0.0)
            elif len(a_vm):
                a.kind = "manuel"
                s = pd.Series({pd.Timestamp(d): v for d, v in zip(a_vm["date"], a_vm["valeur"])})
                s = s.groupby(level=0).last()
                a.value = s.reindex(self.days.union(s.index)).sort_index().ffill().reindex(self.days).fillna(0.0)
                a.manual_active = a.value > 0
            else:
                a.kind = "vide"
                a.value = zeros.copy()

    def _build_prices(self, ops: pd.DataFrame, vm: pd.DataFrame):
        isins = sorted(set(self.supports) | set(ops["isin"].dropna()) if len(ops) else set(self.supports))
        frames = []
        # 1. cours en cache (priorité la plus haute)
        cache = pd.DataFrame(index=self.days)
        if len(self.prices):
            by_ticker = {tk: g.set_index("date")["close_eur"] for tk, g in self.prices.groupby("ticker")}
            for isin in isins:
                s = self.supports.get(isin) or {}
                tk = (s.get("ticker") or "").strip()
                auto = (s.get("cours_auto") or "oui").strip().lower() != "non"
                if tk and auto and tk in by_ticker:
                    ser = by_ticker[tk]
                    ser = ser[~ser.index.duplicated(keep="last")]
                    cache[isin] = ser.reindex(self.days.union(ser.index)).sort_index().ffill().reindex(self.days)
        frames.append(cache)
        # 2. valeurs liquidatives saisies à la main
        manual = pd.DataFrame(index=self.days)
        if len(vm):
            for isin, g in vm[vm["isin"].notna() & (vm["isin"] != "")].groupby("isin"):
                ser = pd.Series({pd.Timestamp(d): v for d, v in zip(g["date"], g["valeur"])}).groupby(level=0).last()
                manual[isin] = ser.reindex(self.days.union(ser.index)).sort_index().ffill().reindex(self.days)
        frames.append(manual)
        # 3. prix des transactions (dernier recours)
        txn = pd.DataFrame(index=self.days)
        if len(ops):
            tr = ops[ops["type"].isin(["achat", "vente"]) & ops["isin"].notna()]
            for isin, g in tr.groupby("isin"):
                pts = {}
                for r in g.to_dict("records"):
                    p = r.get("prix_unitaire")
                    if (p is None or pd.isna(p)) and r.get("quantite"):
                        p = r["montant"] / r["quantite"]
                    if p is not None and not pd.isna(p):
                        pts[pd.Timestamp(r["date"])] = float(p)
                if pts:
                    ser = pd.Series(pts).sort_index()
                    txn[isin] = ser.reindex(self.days.union(ser.index)).sort_index().ffill().reindex(self.days)
        frames.append(txn)
        P = pd.DataFrame(index=self.days, columns=isins, dtype=float)
        for f in frames:
            for c in f.columns:
                P[c] = P[c].combine_first(f[c]) if c in P else f[c]
        self.P = P.astype(float)
        self.price_source = {}
        for isin in isins:
            if isin in cache and cache[isin].notna().any():
                self.price_source[isin] = "cours en ligne"
            elif isin in manual and manual[isin].notna().any():
                self.price_source[isin] = "valeur saisie"
            else:
                self.price_source[isin] = "dernier prix d'opération"

    def _build_ops(self, a: Account, a_ops: pd.DataFrame, a_vm: pd.DataFrame):
        a.kind = "operations"
        recs = sorted(a_ops.to_dict("records"),
                      key=lambda r: (r["date"], OP_ORDER.get(r["type"], 9), r.get("_ligne", 0)))
        cash = 0.0
        qty: dict[str, float] = {}
        cost: dict[str, float] = {}
        cash_eod, qty_eod, ext, inflow = {}, {}, {}, {}
        for r in recs:
            d = pd.Timestamp(r["date"])
            typ, m = r["type"], float(r["montant"] or 0)
            f = float(r.get("frais") or 0) if r.get("frais") is not None and not pd.isna(r.get("frais")) else 0.0
            q = float(r.get("quantite") or 0) if r.get("quantite") is not None and not pd.isna(r.get("quantite")) else 0.0
            isin = r.get("isin")
            e = 0.0
            inn = 0.0
            if typ == "dépôt":
                cash += m; e += m; inn += m
            elif typ == "retrait":
                cash -= m; e -= m; inn -= m
            elif typ == "abondement":
                cash += m; a.abondement += m; inn += m
            elif typ == "intérêts":
                cash += m - f; inn += m - f
            elif typ == "dividende":
                cash += m - f; a.dividends += m - f; inn += m - f
            elif typ == "frais":
                cash -= m; a.fees += m; inn -= m
            elif typ == "achat":
                cash -= m + f
                qty[isin] = qty.get(isin, 0.0) + q
                cost[isin] = cost.get(isin, 0.0) + m + f
                a.fees += f
            elif typ == "vente":
                held = qty.get(isin, 0.0)
                pru = cost.get(isin, 0.0) / held if held else 0.0
                cash += m - f
                a.realized += (m - f) - pru * q
                cost[isin] = cost.get(isin, 0.0) - pru * q
                qty[isin] = held - q
                a.fees += f
            if cash < -0.005:
                a.implicit_deposits += -cash
                e += -cash
                inn += -cash
                cash = 0.0
            ext[d] = ext.get(d, 0.0) + e
            inflow[d] = inflow.get(d, 0.0) + inn
            cash_eod[d] = cash
            qty_eod[d] = dict(qty)
            a.ops.append({"date": r["date"].isoformat(), "type": typ, "isin": isin,
                          "nom": (self.supports.get(isin) or {}).get("nom") if isin else None,
                          "quantite": _r(q, 6) if q else None,
                          "prix_unitaire": _r(r.get("prix_unitaire")) if r.get("prix_unitaire") is not None and not pd.isna(r.get("prix_unitaire")) else None,
                          "montant": _r(m), "frais": _r(f) if f else None, "libelle": r.get("libelle")})
        a.positions = {i: {"qty": qty[i], "cost": cost.get(i, 0.0)} for i in qty if abs(qty[i]) > 1e-9}

        idx = self.days
        a.cash = pd.Series(cash_eod).reindex(idx.union(pd.Index(list(cash_eod)))).sort_index().ffill().reindex(idx).fillna(0.0)
        isins = sorted({i for snap in qty_eod.values() for i in snap})
        Q = pd.DataFrame({d: snap for d, snap in qty_eod.items()}).T.reindex(columns=isins)
        Q = Q.reindex(idx.union(Q.index)).sort_index().ffill().reindex(idx).fillna(0.0)
        a.qty = Q
        P = self.P.reindex(columns=isins)
        missing = (Q > 0) & P.isna()
        if missing.any().any():
            self.warnings.append(f"{a.nom} : prix manquant pour certaines positions, valorisées à 0.")
        pos_val = (Q * P).where(Q != 0, 0.0).fillna(0.0).sum(axis=1)
        computed = a.cash + pos_val
        a.ext_flows = pd.Series(ext).reindex(idx).fillna(0.0)

        if len(a_vm):
            cum_in = pd.Series(inflow).reindex(idx).fillna(0.0).cumsum()
            mv = pd.Series({pd.Timestamp(d): v for d, v in zip(a_vm["date"], a_vm["valeur"])}).groupby(level=0).last()
            m_val = mv.reindex(idx.union(mv.index)).sort_index().ffill().reindex(idx)
            m_date = pd.Series(mv.index, index=mv.index)
            m_date = m_date.reindex(idx.union(mv.index)).sort_index().ffill().reindex(idx)
            cum_at_m = pd.Series([cum_in.get(d, 0.0) if pd.notna(d) else np.nan for d in m_date], index=idx)
            override = m_val + (cum_in - cum_at_m)
            a.manual_active = m_val.notna()
            a.value = computed.where(m_val.isna(), override)
        else:
            a.manual_active = pd.Series(False, index=idx)
            a.value = computed

    def _build_credit(self, a: Account, a_cr: pd.DataFrame, a_sol: pd.DataFrame):
        a.kind = "credit"
        if len(a_cr):
            total = pd.Series(0.0, index=self.days)
            for r in a_cr.to_dict("records"):
                vals = [credit_crd(r["montant"], r["taux"], int(r["duree_mois"]), r["date_debut"], d)
                        for d in self.days]
                total += pd.Series(vals, index=self.days)
            a.value = -total
        elif len(a_sol):
            s = pd.Series({pd.Timestamp(d): abs(v) for d, v in zip(a_sol["date"], a_sol["solde"])}).groupby(level=0).last()
            a.value = -s.reindex(self.days.union(s.index)).sort_index().ffill().reindex(self.days).fillna(0.0)
        else:
            a.value = pd.Series(0.0, index=self.days)

    # ------------------------------------------------------------------ périodes
    def period_start(self, period: str) -> pd.Timestamp:
        p = (period or "TOUT").upper()
        t = self.today
        if p == "7J":
            s = t - pd.Timedelta(days=7)
        elif p == "1M":
            s = t - pd.DateOffset(months=1)
        elif p == "YTD":
            s = pd.Timestamp(t.year, 1, 1) - pd.Timedelta(days=1)
        elif p == "1A":
            s = t - pd.DateOffset(years=1)
        else:
            s = self.start
        return max(pd.Timestamp(s), self.start)

    def accounts_for_view(self, view: str) -> list[Account]:
        v = (view or "net").lower()
        accs = list(self.accounts.values())
        if v == "brut":
            return [a for a in accs if not a.is_liability]
        if v == "financier":
            return [a for a in accs if a.type in FINANCIAL_TYPES]
        return accs

    def total_series(self, accs: list[Account]) -> pd.Series:
        s = pd.Series(0.0, index=self.days)
        for a in accs:
            s = s + a.value
        return s

    @staticmethod
    def downsample(s: pd.Series, start: pd.Timestamp, max_points: int = 400) -> list[dict]:
        s = s[s.index >= start]
        if len(s) > max_points:
            step = math.ceil(len(s) / max_points)
            keep = list(range(0, len(s), step))
            if keep[-1] != len(s) - 1:
                keep.append(len(s) - 1)
            s = s.iloc[keep]
        return [{"d": d.date().isoformat(), "v": _r(v)} for d, v in s.items()]

    def variation(self, accs: list[Account], s: pd.Timestamp, e: pd.Timestamp | None = None) -> dict:
        e = e or self.today
        tot = self.total_series(accs)
        v_s, v_e = float(tot.get(s, 0.0)), float(tot.get(e, 0.0))
        assets = [a for a in accs if not a.is_liability]
        flows_known = bool(assets) and all(a.kind in ("operations", "vide") for a in assets)
        net_flows = sum(float(a.ext_flows[(a.ext_flows.index > s) & (a.ext_flows.index <= e)].sum())
                        for a in accs if a.ext_flows is not None)
        out = {"debut": _r(v_s), "fin": _r(v_e), "variation": _r(v_e - v_s),
               "variation_pct": _r((v_e - v_s) / abs(v_s) * 100) if abs(v_s) > 0.005 else None,
               "versements": _r(net_flows) if flows_known else None}
        if flows_known:
            gain = v_e - v_s - net_flows
            base = v_s + max(net_flows, 0)
            out["plus_value"] = _r(gain)
            out["plus_value_pct"] = _r(gain / base * 100) if base > 0.005 else None
        else:
            out["plus_value"] = None
            out["plus_value_pct"] = None
        return out

    def twr(self, accs: list[Account], s: pd.Timestamp, e: pd.Timestamp | None = None) -> tuple[float | None, pd.Series]:
        """Performance pondérée dans le temps, et son indice base 100."""
        e = e or self.today
        V = self.total_series(accs)
        F = pd.Series(0.0, index=self.days)
        for a in accs:
            F = F + a.ext_flows
        V, F = V[(V.index >= s) & (V.index <= e)], F[(F.index >= s) & (F.index <= e)]
        idx_vals, level, prev, started = [], 1.0, None, False
        for d in V.index:
            v = V[d]
            if prev is None:
                prev = v
                idx_vals.append(100.0)
                started = v > 0.005
                continue
            if prev > 0.005:
                r = (v - F[d]) / prev - 1
                level *= 1 + r
                started = True
            idx_vals.append(level * 100)
            prev = v
        index = pd.Series(idx_vals, index=V.index)
        if not started or len(index) < 2:
            return None, index
        return level - 1, index

    def irr(self, accs: list[Account], s: pd.Timestamp, e: pd.Timestamp | None = None) -> float | None:
        e = e or self.today
        V = self.total_series(accs)
        flows = []
        if V.get(s, 0) > 0.005:
            flows.append((s, -float(V[s])))
        for a in accs:
            f = a.ext_flows[(a.ext_flows.index > s) & (a.ext_flows.index <= e)]
            flows += [(d, -float(x)) for d, x in f.items() if abs(x) > 1e-9]
        flows.append((e, float(V.get(e, 0.0))))
        return xirr(flows)

    def benchmark(self, s: pd.Timestamp, e: pd.Timestamp | None = None) -> tuple[str | None, float | None, pd.Series | None]:
        e = e or self.today
        tk = self.hyp_str("indice_reference")
        if not tk or not len(self.prices):
            return tk, None, None
        g = self.prices[self.prices["ticker"] == tk]
        if not len(g):
            return tk, None, None
        ser = g.set_index("date")["close_eur"]
        ser = ser[~ser.index.duplicated(keep="last")]
        ser = ser.reindex(self.days.union(ser.index)).sort_index().ffill().reindex(self.days)
        ser = ser[(ser.index >= s) & (ser.index <= e)].dropna()
        if len(ser) < 2:
            return tk, None, None
        return tk, float(ser.iloc[-1] / ser.iloc[0] - 1), ser / ser.iloc[0] * 100

    # ------------------------------------------------------------------ répartition
    def breakdown(self, a: Account, d: pd.Timestamp) -> dict[str, float]:
        """Valeur d'un compte à la date d, ventilée par classe d'actifs."""
        if a.is_liability:
            return {}
        v = float(a.value.get(d, 0.0))
        if a.kind != "operations" or (a.manual_active is not None and bool(a.manual_active.get(d, False))):
            return {default_class(a.type): v} if abs(v) > 0.005 else {}
        out: dict[str, float] = {}
        cash = float(a.cash.get(d, 0.0))
        if abs(cash) > 0.005:
            k = "Liquidités" if a.type in CASH_IS_LIQUID else default_class(a.type)
            out[k] = out.get(k, 0.0) + cash
        if a.qty is not None and len(a.qty.columns):
            q = a.qty.loc[d]
            p = self.P.reindex(columns=a.qty.columns).loc[d]
            for isin in a.qty.columns:
                val = float(q[isin] * p[isin]) if q[isin] and not pd.isna(p[isin]) else 0.0
                if abs(val) > 0.005:
                    k = self.classe_of(isin)
                    out[k] = out.get(k, 0.0) + val
        return out

    def allocation(self, d: pd.Timestamp | None = None) -> dict:
        d = d or self.today
        by_class: dict[str, float] = {}
        by_poche: dict[str, float] = {}
        by_cat: dict[str, float] = {}
        for a in self.accounts.values():
            if a.is_liability:
                continue
            for k, v in self.breakdown(a, d).items():
                by_class[k] = by_class.get(k, 0.0) + v
            v = float(a.value.get(d, 0.0))
            pk = a.poche or "Sans poche"
            by_poche[pk] = by_poche.get(pk, 0.0) + v
            by_cat[a.category] = by_cat.get(a.category, 0.0) + v

        def fmt(dct):
            tot = sum(v for v in dct.values() if v > 0)
            rows = [{"nom": k, "valeur": _r(v), "part": _r(v / tot * 100, 1) if tot else None}
                    for k, v in dct.items() if abs(v) > 0.005]
            return sorted(rows, key=lambda r: -(r["valeur"] or 0))
        return {"classes": fmt(by_class), "poches": fmt(by_poche), "categories": fmt(by_cat)}

    # ------------------------------------------------------------------ vues API
    def summary(self, view: str, period: str) -> dict:
        s = self.period_start(period)
        accs = self.accounts_for_view(view)
        tot = self.total_series(accs)
        var = self.variation(accs, s)
        inv = [a for a in self.accounts.values() if a.kind == "operations"]
        perf, perf_index = self.twr(inv, s) if inv else (None, None)
        tk, bench, bench_index = self.benchmark(s)
        cats = {}
        for a in self.accounts.values():
            if view != "net" and a not in accs:
                continue
            cats.setdefault(a.category, []).append(a)
        categories = []
        for cat in sorted(cats, key=lambda c: CATEGORY_ORDER.index(c) if c in CATEGORY_ORDER else 99):
            al = cats[cat]
            v = self.variation(al, s)
            categories.append({"categorie": cat, "comptes": len(al), "valeur": v["fin"],
                               "variation": v["variation"], "variation_pct": v["variation_pct"],
                               "passif": all(a.is_liability for a in al),
                               "serie": self.downsample(self.total_series(al), s, 40)})
        brut = self.total_series(self.accounts_for_view("brut"))
        net = self.total_series(self.accounts_for_view("net"))
        fin = self.total_series(self.accounts_for_view("financier"))
        return {
            "vue": view, "periode": period, "debut": s.date().isoformat(), "fin": self.today.date().isoformat(),
            "total": _r(float(tot.iloc[-1])) if len(tot) else 0,
            "totaux": {"brut": _r(float(brut.iloc[-1])), "net": _r(float(net.iloc[-1])),
                       "financier": _r(float(fin.iloc[-1]))},
            "variation": var,
            "serie": self.downsample(tot, s),
            "repartition": self.allocation(),
            "categories": categories,
            "performance": {"twr": _r(perf * 100) if perf is not None else None,
                            "indice": tk, "indice_perf": _r(bench * 100) if bench is not None else None,
                            "serie": self._compare(perf_index, bench_index)},
            "objectifs": [{k: g[k] for k in ("poche", "nom", "actuel", "cible", "progression", "statut")}
                          for g in self.goals()["objectifs"]],
            "alertes": self.warnings,
        }

    @staticmethod
    def _compare(perf_index, bench_index, max_points=200) -> list[dict]:
        if perf_index is None or not len(perf_index):
            return []
        df = pd.DataFrame({"moi": perf_index})
        if bench_index is not None:
            df["indice"] = bench_index.reindex(df.index).ffill()
        if len(df) > max_points:
            step = math.ceil(len(df) / max_points)
            df = pd.concat([df.iloc[::step], df.iloc[[-1]]]).drop_duplicates()
        return [{"d": d.date().isoformat(), "moi": _r(r["moi"]),
                 "indice": _r(r.get("indice")) if "indice" in df else None} for d, r in df.iterrows()]

    def account_row(self, a: Account, s: pd.Timestamp) -> dict:
        v = self.variation([a], s)
        return {"id": a.id, "nom": a.nom, "type": a.type, "categorie": a.category, "poche": a.poche,
                "etablissement": a.etablissement, "source": a.kind, "passif": a.is_liability,
                "valeur": v["fin"], "variation": v["variation"], "variation_pct": v["variation_pct"],
                "plus_value": v["plus_value"], "plus_value_pct": v["plus_value_pct"],
                "serie": self.downsample(a.value, s, 40)}

    def accounts_list(self, period: str) -> dict:
        s = self.period_start(period)
        groups: dict[str, list] = {}
        for a in self.accounts.values():
            groups.setdefault(a.category, []).append(self.account_row(a, s))
        out = []
        for cat in sorted(groups, key=lambda c: CATEGORY_ORDER.index(c) if c in CATEGORY_ORDER else 99):
            rows = sorted(groups[cat], key=lambda r: -abs(r["valeur"] or 0))
            out.append({"categorie": cat, "total": _r(sum(r["valeur"] or 0 for r in rows)), "comptes": rows})
        return {"periode": period, "debut": s.date().isoformat(), "groupes": out}

    def _position_row(self, isin: str, qty: float, cost: float, s: pd.Timestamp, holders: list[dict]) -> dict:
        sup = self.supports.get(isin) or {}
        p_e = self.P[isin].get(self.today) if isin in self.P else None
        p_s = self.P[isin].get(s) if isin in self.P else None
        p_e = None if p_e is None or pd.isna(p_e) else float(p_e)
        p_s = None if p_s is None or pd.isna(p_s) else float(p_s)
        value = qty * p_e if p_e is not None else None
        pv = value - cost if value is not None else None
        var_eur = qty * (p_e - p_s) if p_e is not None and p_s is not None else None
        return {"isin": isin, "nom": sup.get("nom") or isin, "ticker": sup.get("ticker"),
                "classe": self.classe_of(isin), "quantite": _r(qty, 6),
                "pru": _r(cost / qty) if qty else None, "prix_de_revient": _r(cost),
                "prix_actuel": _r(p_e, 4), "valeur": _r(value), "plus_value": _r(pv),
                "plus_value_pct": _r(pv / cost * 100) if pv is not None and cost else None,
                "variation_periode": _r(var_eur),
                "variation_periode_pct": _r((p_e / p_s - 1) * 100) if p_e and p_s else None,
                "source_prix": self.price_source.get(isin), "ter": sup.get("ter"),
                "comptes": holders}

    def positions(self, period: str) -> dict:
        s = self.period_start(period)
        agg: dict[str, dict] = {}
        for a in self.accounts.values():
            for isin, p in a.positions.items():
                g = agg.setdefault(isin, {"qty": 0.0, "cost": 0.0, "holders": []})
                g["qty"] += p["qty"]
                g["cost"] += p["cost"]
                g["holders"].append({"id": a.id, "nom": a.nom, "quantite": _r(p["qty"], 6)})
        rows = [self._position_row(i, g["qty"], g["cost"], s, g["holders"]) for i, g in agg.items()]
        groups: dict[str, list] = {}
        for r in rows:
            groups.setdefault(r["classe"], []).append(r)
        out = []
        for k, rs in sorted(groups.items(), key=lambda kv: -sum(r["valeur"] or 0 for r in kv[1])):
            rs.sort(key=lambda r: -(r["valeur"] or 0))
            tot = sum(r["valeur"] or 0 for r in rs)
            var = sum(r["variation_periode"] or 0 for r in rs)
            out.append({"classe": k, "total": _r(tot), "variation_periode": _r(var),
                        "variation_periode_pct": _r(var / (tot - var) * 100) if abs(tot - var) > 0.005 else None,
                        "positions": rs})
        return {"periode": period, "debut": s.date().isoformat(), "groupes": out}

    def account_detail(self, account_id: str, period: str) -> dict | None:
        a = self.accounts.get(account_id)
        if not a:
            return None
        s = self.period_start(period)
        row = self.account_row(a, s)
        row["serie"] = self.downsample(a.value, s)
        row["info"] = a.info
        positions = [self._position_row(i, p["qty"], p["cost"], s, [{"id": a.id, "nom": a.nom, "quantite": _r(p["qty"], 6)}])
                     for i, p in a.positions.items()]
        positions.sort(key=lambda r: -(r["valeur"] or 0))
        twr, _ = self.twr([a], s) if a.kind == "operations" else (None, None)
        irr = self.irr([a], s) if a.kind == "operations" else None
        tk, bench, _ = self.benchmark(s)
        row.update({
            "positions": positions,
            "liquidites": _r(float(a.cash.iloc[-1])) if a.cash is not None else None,
            "operations": list(reversed(a.ops)),
            "analyse": {"twr": _r(twr * 100) if twr is not None else None,
                        "tri": _r(irr * 100) if irr is not None else None,
                        "indice": tk, "indice_perf": _r(bench * 100) if bench is not None else None,
                        "plus_values_realisees": _r(a.realized), "dividendes": _r(a.dividends),
                        "frais": _r(a.fees), "abondement": _r(a.abondement),
                        "versements_deduits": _r(a.implicit_deposits),
                        "versements_nets": _r(float(a.ext_flows.sum())) if a.ext_flows is not None else None,
                        "repartition": [{"nom": k, "valeur": _r(v)} for k, v in sorted(
                            self.breakdown(a, self.today).items(), key=lambda kv: -kv[1])]},
        })
        if a.is_liability:
            row["echeanciers"] = [
                {"montant": r["montant"], "taux": r["taux"], "duree_mois": r["duree_mois"],
                 "date_debut": r["date_debut"].isoformat() if r["date_debut"] else None,
                 "lignes": credit_schedule(r["montant"], r["taux"], int(r["duree_mois"]), r["date_debut"])}
                for r in self.t["credits"][self.t["credits"]["id_compte"] == a.id].to_dict("records")]
        return row

    # ------------------------------------------------------------------ fiche d'un titre
    def security(self, isin: str, period: str) -> dict | None:
        """Cours d'un titre sur la période, opérations sur ce titre (tous comptes) et PRU dans le temps."""
        held = [(a, a.positions.get(isin)) for a in self.accounts.values()]
        ops = [(a, o) for a in self.accounts.values() for o in a.ops if o.get("isin") == isin]
        if isin not in self.supports and not ops:
            return None
        s = self.period_start(period)
        qty = sum(p["qty"] for _, p in held if p)
        cost = sum(p["cost"] for _, p in held if p)
        holders = [{"id": a.id, "nom": a.nom, "quantite": _r(p["qty"], 6)} for a, p in held if p]
        row = self._position_row(isin, qty, cost, s, holders)
        px = self.P[isin].dropna() if isin in self.P else pd.Series(dtype=float)
        # PRU après chaque opération, tous comptes confondus (coût moyen pondéré, frais d'achat inclus)
        q_run, c_run, pru_pts, events = 0.0, 0.0, [], []
        for a, o in sorted(ops, key=lambda x: (x[1]["date"], OP_ORDER.get(x[1]["type"], 9))):
            q = o.get("quantite") or 0.0
            if o["type"] == "achat":
                q_run += q
                c_run += (o["montant"] or 0.0) + (o["frais"] or 0.0)
            elif o["type"] == "vente" and q_run:
                c_run -= c_run / q_run * q
                q_run -= q
            pru_pts.append((pd.Timestamp(o["date"]), c_run / q_run if q_run > 1e-9 else None))
            events.append({"date": o["date"], "type": o["type"], "compte": a.nom, "quantite": o.get("quantite"),
                           "prix_unitaire": o.get("prix_unitaire"), "montant": o["montant"], "frais": o.get("frais")})
        pru = pd.Series({d: v for d, v in pru_pts}, dtype=float).groupby(level=0).last() if pru_pts else pd.Series(dtype=float)
        serie = []
        if len(px):
            window = px[px.index >= s]
            if len(window) > 400:
                window = window.iloc[np.linspace(0, len(window) - 1, 400).astype(int)]
            pru_d = pru.reindex(px.index.union(pru.index)).sort_index().ffill().reindex(window.index) if len(pru) else None
            for d, v in window.items():
                pv = pru_d.get(d) if pru_d is not None else None
                serie.append({"d": d.date().isoformat(), "cours": _r(float(v), 4),
                              "pru": _r(float(pv), 4) if pv is not None and not pd.isna(pv) else None})
        first = float(px[px.index >= s].iloc[0]) if len(px[px.index >= s]) else None
        last = float(px.iloc[-1]) if len(px) else None
        sup = self.supports.get(isin) or {}
        return {**row, "zone": sup.get("zone"), "secteur": sup.get("secteur"), "devise": sup.get("devise"),
                "periode": period, "debut": s.date().isoformat(),
                "perf_periode": _r((last / first - 1) * 100) if first and last else None,
                "plus_haut": _r(float(px[px.index >= s].max()), 4) if len(px[px.index >= s]) else None,
                "plus_bas": _r(float(px[px.index >= s].min()), 4) if len(px[px.index >= s]) else None,
                "serie": serie, "operations": list(reversed(events)),
                "dividendes": _r(sum((e["montant"] or 0) - (e["frais"] or 0) for e in events if e["type"] == "dividende"))}

    # ------------------------------------------------------------------ objectifs
    def goals(self) -> dict:
        obj = self.t.get("objectifs", pd.DataFrame())
        depenses = self.hyp_num("depenses_mensuelles")
        out = []
        for r in obj.to_dict("records"):
            poche = r.get("poche")
            if not poche:
                continue
            accs = [a for a in self.accounts.values() if (a.poche or "") == poche and not a.is_liability]
            serie = self.total_series(accs) if accs else pd.Series(0.0, index=self.days)
            current = float(serie.iloc[-1]) if len(serie) else 0.0
            target = r.get("montant_cible")
            target = float(target) if target is not None and not pd.isna(target) else None
            date_cible = r.get("date_cible")
            monthly = r.get("versement_mensuel")
            monthly = float(monthly) if monthly is not None and not pd.isna(monthly) else 0.0
            rate = r.get("rendement_vise")
            rate = float(rate) if rate is not None and not pd.isna(rate) else 0.0
            rm = (1 + rate) ** (1 / 12) - 1
            months_left = None
            if date_cible:
                dc = pd.Timestamp(date_cible)
                months_left = max(0, (dc.year - self.today.year) * 12 + dc.month - self.today.month)

            def fv(n, p=monthly, c=current):
                if rm == 0:
                    return c + p * n
                g = (1 + rm) ** n
                return c * g + p * (g - 1) / rm

            est = None
            if target is not None and current < target and (monthly > 0 or rm > 0):
                for n in range(0, 12 * 80 + 1):
                    if fv(n) >= target:
                        est = (self.today + pd.DateOffset(months=n)).date()
                        break
            needed = None
            if target is not None and months_left:
                g = (1 + rm) ** months_left
                rest = target - current * g
                needed = max(0.0, rest * rm / (g - 1)) if rm else max(0.0, rest / months_left)
            needed_rate = None
            if target is not None and months_left and current < target:
                lo, hi = -0.5, 1.0

                def gap(rr):
                    m = (1 + rr) ** (1 / 12) - 1
                    g2 = (1 + m) ** months_left
                    return (current * g2 + (monthly * (g2 - 1) / m if m else monthly * months_left)) - target
                if gap(lo) < 0 < gap(hi):
                    for _ in range(80):
                        mid = (lo + hi) / 2
                        if gap(mid) > 0:
                            hi = mid
                        else:
                            lo = mid
                    needed_rate = (lo + hi) / 2
            if target is None:
                statut = "Sans cible"
            elif current >= target - 0.005:
                statut = "Atteint"
            elif not date_cible:
                statut = "En cours"
            elif est is not None and pd.Timestamp(est) <= pd.Timestamp(date_cible):
                statut = "Dans les temps"
            else:
                statut = "En retard"
            proj = []
            horizon = months_left if months_left else (
                max(1, (pd.Timestamp(est).year - self.today.year) * 12 + pd.Timestamp(est).month - self.today.month) if est else 24)
            for n in range(0, min(horizon, 12 * 50) + 1, max(1, horizon // 60 or 1)):
                proj.append({"d": (self.today + pd.DateOffset(months=n)).date().isoformat(), "v": _r(fv(n))})
            g = {
                "poche": poche, "nom": r.get("nom") or poche, "actuel": _r(current), "cible": _r(target),
                "progression": _r(min(current / target * 100, 999), 1) if target else None,
                "date_cible": date_cible.isoformat() if date_cible else None, "mois_restants": months_left,
                "versement_prevu": _r(monthly), "versement_necessaire": _r(needed),
                "rendement_vise": _r(rate * 100), "rendement_necessaire": _r(needed_rate * 100) if needed_rate is not None else None,
                "date_estimee": est.isoformat() if est else None, "statut": statut,
                "cible_atteignable": _r(fv(months_left)) if months_left else None,
                "profil_risque": r.get("profil_risque"), "supports_adaptes": r.get("supports_adaptes"),
                "regle_de_gestion": r.get("regle_de_gestion"),
                "comptes": [{"id": a.id, "nom": a.nom, "valeur": _r(float(a.value.iloc[-1]))} for a in accs],
                "historique": self.downsample(serie, self.start, 120), "projection": proj,
            }
            if depenses and poche.lower().startswith("s") and "curit" in poche.lower():
                g["mois_couverts"] = _r(current / depenses, 1)
                g["mois_vises"] = self.hyp_num("mois_securite")
            out.append(g)
        return {"objectifs": out, "depenses_mensuelles": depenses}

    # ------------------------------------------------------------------ analyse
    def analysis(self, period: str) -> dict:
        s = self.period_start(period)
        inv = [a for a in self.accounts.values() if a.kind == "operations"]
        twr, idx = self.twr(inv, s) if inv else (None, None)
        irr = self.irr(inv, s) if inv else None
        tk, bench, bidx = self.benchmark(s)
        # performance par classe : rendement des cours pondéré par les quantités détenues
        Q = None
        for a in inv:
            if a.qty is None or not len(a.qty.columns):
                continue
            Q = a.qty if Q is None else Q.add(a.qty, fill_value=0.0)
        classes = []
        if Q is not None:
            P = self.P.reindex(columns=Q.columns)
            Qs, Ps = Q[Q.index >= s], P[P.index >= s]
            groups: dict[str, list] = {}
            for isin in Q.columns:
                groups.setdefault(self.classe_of(isin), []).append(isin)
            for k, cols in groups.items():
                q_prev = Qs[cols].shift(1)
                p_prev = Ps[cols].shift(1)
                pnl = (q_prev * (Ps[cols] - p_prev)).sum(axis=1, min_count=1)
                base = (q_prev * p_prev).sum(axis=1, min_count=1)
                r = (pnl / base).where(base > 0.005).fillna(0.0)
                level = (1 + r).cumprod() * 100
                val = float((Q.loc[self.today, cols] * P.loc[self.today, cols]).fillna(0).sum())
                classes.append({"classe": k, "valeur": _r(val), "perf": _r(level.iloc[-1] - 100) if len(level) else None,
                                "serie": self.downsample(level, s, 120)})
            classes.sort(key=lambda c: -(c["valeur"] or 0))
        # dividendes par mois
        div = {}
        for a in inv:
            for o in a.ops:
                if o["type"] in ("dividende", "intérêts"):
                    m = o["date"][:7]
                    div[m] = div.get(m, 0.0) + (o["montant"] or 0) - (o["frais"] or 0)
        last12 = sum(v for m, v in div.items() if m >= (self.today - pd.DateOffset(months=12)).strftime("%Y-%m"))
        months = [(self.today - pd.DateOffset(months=i)).strftime("%Y-%m") for i in range(23, -1, -1)]
        nxt = [(self.today + pd.DateOffset(months=i)).strftime("%Y-%m") for i in range(1, 13)]
        fin_value = float(self.total_series(inv).iloc[-1]) if inv else 0.0
        # versements nets par mois
        flows = pd.Series(0.0, index=self.days)
        for a in inv:
            flows = flows + a.ext_flows
        fm = flows.groupby(flows.index.strftime("%Y-%m")).sum()
        return {
            "periode": period, "debut": s.date().isoformat(),
            "portefeuille": {"twr": _r(twr * 100) if twr is not None else None,
                             "tri": _r(irr * 100) if irr is not None else None,
                             "indice": tk, "indice_perf": _r(bench * 100) if bench is not None else None,
                             "serie": self._compare(idx, bidx),
                             "plus_values_realisees": _r(sum(a.realized for a in inv)),
                             "frais": _r(sum(a.fees for a in inv)),
                             "abondement": _r(sum(a.abondement for a in inv))},
            "classes": classes,
            "repartition": self.allocation(),
            "dividendes": {"par_mois": [{"mois": m, "montant": _r(div.get(m, 0.0))} for m in months],
                           "projection": [{"mois": m, "montant": _r(div.get(
                               (pd.Timestamp(m + "-01") - pd.DateOffset(years=1)).strftime("%Y-%m"), 0.0))} for m in nxt],
                           "douze_mois": _r(last12),
                           "rendement": _r(last12 / fin_value * 100) if fin_value > 0 else None},
            "versements": [{"mois": m, "montant": _r(fm.get(m, 0.0))} for m in months],
        }

    # ------------------------------------------------------------------ frais
    def fees(self, years: int = 30) -> dict:
        """Scanner de frais : frais des supports (TER) et des enveloppes, coût projeté.

        Projection sur le capital actuel, sans nouveaux versements, au rendement
        `rendement_actions` des Hypothèses (5 % si absent).
        """
        r = self.hyp_num("rendement_actions", 0.05)
        ref = self.hyp_num("frais_etf")

        def cost(value, rate, n=years):
            return value * ((1 + r) ** n - (1 + r - rate) ** n)

        def level(rate, kind):
            hi, mid = (0.006, 0.003) if kind == "enveloppe" else (0.005, 0.002)
            return "élevé" if rate >= hi else "moyen" if rate >= mid else "faible"

        rows, base = [], 0.0
        for a in self.accounts.values():
            if a.is_liability:
                continue
            v_acc = float(a.value.iloc[-1])
            if v_acc <= 0.005:
                continue
            env = a.info.get("frais_enveloppe")
            env = float(env) if env is not None and not pd.isna(env) else 0.0
            counted = False
            for isin, p in a.positions.items():
                price = self.P[isin].get(self.today) if isin in self.P else None
                if price is None or pd.isna(price):
                    continue
                val = p["qty"] * float(price)
                ter = (self.supports.get(isin) or {}).get("ter")
                if ter is None or pd.isna(ter):
                    continue
                ter = float(ter)
                counted = True
                rows.append({"compte": a.nom, "compte_id": a.id, "support": (self.supports.get(isin) or {}).get("nom") or isin,
                             "isin": isin, "type": "support", "valeur": _r(val), "taux": _r(ter * 100, 3),
                             "frais_annuels": _r(val * ter), f"cout_{years}_ans": _r(cost(val, ter)),
                             "niveau": level(ter, "support"),
                             "economie_possible": _r(cost(val, ter) - cost(val, ref)) if ref is not None and ter > ref else None})
            if env > 0:
                counted = True
                rows.append({"compte": a.nom, "compte_id": a.id, "support": "Frais de l'enveloppe", "isin": None,
                             "type": "enveloppe", "valeur": _r(v_acc), "taux": _r(env * 100, 3),
                             "frais_annuels": _r(v_acc * env), f"cout_{years}_ans": _r(cost(v_acc, env)),
                             "niveau": level(env, "enveloppe"), "economie_possible": None})
            if counted:
                base += v_acc
        total = sum(x["frais_annuels"] or 0 for x in rows)
        rate = total / base if base > 0.005 else 0.0
        proj = [{"annee": y, "sans_frais": _r(base * (1 + r) ** y), "avec_frais": _r(base * (1 + r - rate) ** y)}
                for y in range(0, years + 1)]
        rows.sort(key=lambda x: -(x["frais_annuels"] or 0))
        return {"capital": _r(base), "frais_annuels": _r(total), "taux_moyen": _r(rate * 100, 3),
                "cout_total": _r(cost(base, rate)), "annees": years, "rendement_suppose": _r(r * 100),
                "repere": _r(ref * 100, 3) if ref is not None else None,
                "economie_possible": _r(sum(x["economie_possible"] or 0 for x in rows)),
                "lignes": rows, "projection": proj}

    # ------------------------------------------------------------------ diversification
    def diversification(self) -> dict:
        """Exposition des placements cotés par zone, secteur et taille, et concentration."""
        lines = []
        for a in self.accounts.values():
            for isin, p in a.positions.items():
                price = self.P[isin].get(self.today) if isin in self.P else None
                if price is None or pd.isna(price):
                    continue
                lines.append((isin, p["qty"] * float(price)))
        by_isin: dict[str, float] = {}
        for isin, v in lines:
            by_isin[isin] = by_isin.get(isin, 0.0) + v
        total = sum(v for v in by_isin.values() if v > 0)

        def split(field):
            out: dict[str, float] = {}
            for isin, v in by_isin.items():
                k = ((self.supports.get(isin) or {}).get(field) or "").strip() or "Non renseigné"
                out[k] = out.get(k, 0.0) + v
            return sorted(({"nom": k, "valeur": _r(v), "part": _r(v / total * 100, 1) if total else None}
                           for k, v in out.items() if v > 0.005), key=lambda x: -(x["valeur"] or 0))

        weights = [v / total for v in by_isin.values() if v > 0] if total else []
        hhi = sum(w * w for w in weights)
        top = max(by_isin.items(), key=lambda kv: kv[1]) if by_isin else None
        return {"total": _r(total), "lignes": len(weights),
                "plus_grosse_ligne": {"nom": (self.supports.get(top[0]) or {}).get("nom") or top[0],
                                      "part": _r(top[1] / total * 100, 1)} if top and total else None,
                "lignes_equivalentes": _r(1 / hhi, 1) if hhi else None,
                "zones": split("zone"), "secteurs": split("secteur"), "tailles": split("taille")}

    # ------------------------------------------------------------------ budget
    INTERNAL = {"virement interne"}
    SAVINGS = {"épargne", "epargne"}

    def _budget_frame(self) -> pd.DataFrame:
        mv = self.t.get("mouvements", pd.DataFrame())
        if not len(mv):
            return pd.DataFrame(columns=["date", "id_compte", "libelle", "montant", "categorie", "sous_categorie", "mois"])
        rules = [(str(r["mot_cle"]).lower(), r["categorie"], r.get("sous_categorie"))
                 for r in self.t.get("regles", pd.DataFrame()).to_dict("records") if r.get("mot_cle") and r.get("categorie")]
        rows = []
        for r in mv.to_dict("records"):
            if r.get("date") is None or r.get("montant") is None:
                continue
            lib = str(r.get("libelle") or "")
            cat, sub = r.get("categorie"), None
            if cat is None or (isinstance(cat, float) and math.isnan(cat)) or not str(cat).strip():
                low = lib.lower()
                hit = next(((c, sc) for k, c, sc in rules if k and k in low), None)
                bank = r.get("categorie_banque")
                bank = str(bank).strip() if bank is not None and not (isinstance(bank, float) and math.isnan(bank)) else ""
                cat, sub = hit if hit else ((bank, None) if bank else ("À catégoriser", None))
            rows.append({"date": pd.Timestamp(r["date"]), "id_compte": r.get("id_compte"), "libelle": lib,
                         "montant": float(r["montant"]), "categorie": cat, "sous_categorie": sub})
        df = pd.DataFrame(rows)
        df["mois"] = df["date"].dt.strftime("%Y-%m")
        return df

    @staticmethod
    def _norm_label(lib: str) -> str:
        import re
        t = re.sub(r"[0-9/.:*#-]+", " ", lib.lower())
        t = re.sub(r"\b(prlv|prelevement|sepa|cb|carte|vir|virement|du|le|la)\b", " ", t)
        return " ".join(t.split())

    def subscriptions(self, df: pd.DataFrame) -> list[dict]:
        """Prélèvements récurrents : même libellé, montant stable, environ un mois d'écart, au moins 3 fois."""
        out = []
        dep = df[df["montant"] < 0]
        if "nature" in dep:
            dep = dep[dep["nature"] == "depense"]
        dep = dep.copy()
        if not len(dep):
            return out
        dep["cle"] = dep["libelle"].map(self._norm_label)
        for key, g in dep.groupby("cle"):
            if len(g) < 3 or not key:
                continue
            g = g.sort_values("date")
            gaps = g["date"].diff().dt.days.dropna()
            amounts = g["montant"].abs()
            if not (25 <= gaps.median() <= 35) or amounts.std(ddof=0) > 0.15 * amounts.mean():
                continue
            last = g["date"].iloc[-1]
            if (self.today - last).days > 45:
                continue
            out.append({"nom": g["libelle"].iloc[-1], "categorie": g["categorie"].iloc[-1],
                        "montant_mensuel": _r(float(amounts.iloc[-3:].median())),
                        "dernier": last.date().isoformat(),
                        "prochain": (last + pd.Timedelta(days=int(round(gaps.median())))).date().isoformat(),
                        "occurrences": int(len(g))})
        return sorted(out, key=lambda x: -(x["montant_mensuel"] or 0))

    def budget(self, mois: str | None = None) -> dict:
        df = self._budget_frame()
        if not len(df):
            return {"mois": None, "mois_disponibles": [], "vide": True}
        months = sorted(df["mois"].unique())
        with_income = sorted(df.loc[df["montant"] > 0, "mois"].unique())
        mois = mois if mois in months else (with_income[-1] if with_income else months[-1])
        cat_low = df["categorie"].str.lower()
        df["nature"] = np.where(cat_low.isin(self.INTERNAL), "interne",
                                np.where(cat_low.isin(self.SAVINGS), "epargne",
                                         np.where(df["montant"] >= 0, "revenu", "depense")))

        def totals(g):
            rev = float(g.loc[g["nature"] == "revenu", "montant"].sum())
            dep = float(-g.loc[g["nature"] == "depense", "montant"].sum())
            epa = float(-g.loc[g["nature"] == "epargne", "montant"].sum())
            return rev, dep, epa

        m = df[df["mois"] == mois]
        rev, dep, epa = totals(m)
        cats = []
        dm = m[m["nature"] == "depense"]
        for c, g in dm.groupby("categorie"):
            val = float(-g["montant"].sum())
            subs = [{"nom": k, "montant": _r(float(-x["montant"].sum()))} for k, x in g.groupby(g["sous_categorie"].fillna("Autre"))]
            cats.append({"nom": c, "valeur": _r(val), "part": _r(val / dep * 100, 1) if dep else None,
                         "transactions": int(len(g)), "sous_categories": sorted(subs, key=lambda x: -x["montant"])})
        cats.sort(key=lambda x: -(x["valeur"] or 0))
        incomes = [{"nom": c, "valeur": _r(float(g["montant"].sum()))} for c, g in m[m["nature"] == "revenu"].groupby("categorie")]
        # flux : revenus -> budget -> dépenses, épargne, reste
        nodes = [{"name": i["nom"]} for i in incomes] + [{"name": "Budget du mois"}]
        hub = len(nodes) - 1
        links = [{"source": k, "target": hub, "value": i["valeur"]} for k, i in enumerate(incomes) if i["valeur"] and i["valeur"] > 0]
        outs = [(c["nom"], c["valeur"]) for c in cats] + ([("Épargne", _r(epa))] if epa > 0.005 else [])
        rest = rev - dep - epa
        if rest > 0.005:
            outs.append(("Reste", _r(rest)))
        for name, val in outs:
            nodes.append({"name": name})
            links.append({"source": hub, "target": len(nodes) - 1, "value": val})
        trend = []
        for mo in months[-12:]:
            r_, d_, e_ = totals(df[df["mois"] == mo])
            trend.append({"mois": mo, "revenus": _r(r_), "depenses": _r(d_), "epargne": _r(e_)})
        tx = m.sort_values("date", ascending=False)
        subs = self.subscriptions(df)
        return {"mois": mois, "mois_disponibles": months, "vide": False,
                "revenus": _r(rev), "depenses": _r(dep), "epargne": _r(epa), "restant": _r(rev - dep),
                "taux_epargne": _r(epa / rev * 100, 1) if rev > 0 else None,
                "categories": cats, "revenus_detail": incomes,
                "flux": {"nodes": nodes, "links": links} if links else None,
                "tendance": trend,
                "abonnements": subs, "abonnements_total": _r(sum(x["montant_mensuel"] or 0 for x in subs)),
                "a_categoriser": int((m["categorie"] == "À catégoriser").sum()),
                "transactions": [{"date": r["date"].date().isoformat(), "libelle": r["libelle"], "categorie": r["categorie"],
                                  "sous_categorie": r["sous_categorie"], "montant": _r(r["montant"]), "nature": r["nature"]}
                                 for r in tx.to_dict("records")]}

    # ------------------------------------------------------------------ simulation
    def simulation(self, versement: float | None = None, rendement: float | None = None,
                   volatilite: float | None = None, annees: int = 40, scenarios: int = 2000, seed: int = 42) -> dict:
        """Indépendance financière par Monte-Carlo, en euros d'aujourd'hui.

        Capital de départ : patrimoine brut hors immobilier. Cible : dépenses annuelles / taux de retrait.
        Rendements mensuels log-normaux, inflation déduite, versement constant en euros d'aujourd'hui.
        """
        start_cap = float(sum(float(a.value.iloc[-1]) for a in self.accounts.values()
                              if not a.is_liability and a.type != "Immobilier"))
        obj = self.t.get("objectifs", pd.DataFrame())
        planned = float(pd.to_numeric(obj.get("versement_mensuel", pd.Series(dtype=float)), errors="coerce").fillna(0).sum()) if len(obj) else 0.0
        if versement is None:
            versement = planned if planned > 0 else (self.hyp_num("solde_mensuel_prevu", 0.0) or 0.0)
        r = rendement if rendement is not None else self.hyp_num("rendement_actions", 0.05)
        vol = volatilite if volatilite is not None else self.hyp_num("volatilite_actions", 0.15)
        infl = self.hyp_num("inflation", 0.02)
        withdraw = self.hyp_num("taux_retrait", 0.04)
        dep = self.hyp_num("depenses_mensuelles")
        target = dep * 12 / withdraw if dep and withdraw else None
        rng = np.random.default_rng(seed)
        mu = math.log(1 + r) / 12
        s = vol / math.sqrt(12)
        defl = (1 + infl) ** (-1 / 12)
        W = np.full(scenarios, start_cap, dtype=float)
        reached = np.zeros(scenarios, dtype=bool)
        first_year = np.full(scenarios, np.nan)
        serie, proba = [], []
        for y in range(1, annees + 1):
            for _ in range(12):
                g = np.exp(mu - 0.5 * s * s + s * rng.standard_normal(scenarios)) * defl
                W = W * g + versement
            if target:
                hit = (W >= target) & ~reached
                first_year[hit] = y
                reached |= W >= target
            p10, p50, p90 = np.percentile(W, [10, 50, 90])
            serie.append({"annee": y, "p10": _r(p10), "p50": _r(p50), "p90": _r(p90)})
            proba.append({"annee": y, "proba": _r(float(reached.mean() * 100), 1) if target else None})
        serie.insert(0, {"annee": 0, "p10": _r(start_cap), "p50": _r(start_cap), "p90": _r(start_cap)})
        med = float(np.nanmedian(first_year)) if target and np.isfinite(first_year).sum() > scenarios / 2 else None
        return {"capital_depart": _r(start_cap), "versement": _r(versement), "rendement": _r(r * 100, 2),
                "volatilite": _r(vol * 100, 2), "inflation": _r(infl * 100, 2), "taux_retrait": _r(withdraw * 100, 2),
                "depenses_mensuelles": _r(dep), "cible": _r(target), "scenarios": scenarios, "annees": annees,
                "annee_mediane": int(med) if med is not None else None,
                "date_mediane": str(self.today.year + int(med)) if med is not None else None,
                "proba": proba, "serie": serie,
                "proba_10_20_30": {str(k): next((p["proba"] for p in proba if p["annee"] == k), None) for k in (10, 20, 30)}}

    # ------------------------------------------------------------------ dividendes
    def dividends(self) -> dict:
        """Dividendes reçus (opérations « dividende », nets de frais) et projection sur 12 mois.

        Projection : chaque dividende des 12 derniers mois revient un an plus tard, au même montant
        par part, multiplié par la quantité détenue aujourd'hui. Sans ISIN : même montant."""
        t = self.today
        y1 = t - pd.DateOffset(years=1)
        recs = []
        for a in self.accounts.values():
            if a.kind != "operations":
                continue
            for o in a.ops:
                if o["type"] != "dividende":
                    continue
                d = pd.Timestamp(o["date"])
                isin = o["isin"] or None
                held = None
                if isin and a.qty is not None and isin in a.qty.columns:
                    col = a.qty[isin]
                    prev = col[col.index < d]
                    held = float(prev.iloc[-1]) if len(prev) else float(col.get(d, 0.0) or 0.0)
                now_q = a.positions.get(isin, {}).get("qty", 0.0) if isin else None
                recs.append({"date": d, "compte": a.nom, "isin": isin, "montant": (o["montant"] or 0.0) - (o["frais"] or 0.0),
                             "held": held, "now_q": now_q})
        proj = []
        for r in recs:
            if r["date"] <= y1:
                continue
            if r["isin"]:
                if not r["now_q"]:
                    continue
                amt = r["montant"] / r["held"] * r["now_q"] if r["held"] else r["montant"]
            else:
                amt = r["montant"]
            proj.append({"date": r["date"] + pd.DateOffset(years=1), "isin": r["isin"], "compte": r["compte"], "montant": amt})

        def name(isin, compte):
            return (self.supports.get(isin) or {}).get("nom") or isin if isin else f"{compte} (sans titre)"

        months = [(t.to_period("M") + k) for k in range(-11, 13)]
        mois = []
        for m in months:
            recu = sum(r["montant"] for r in recs if r["date"].to_period("M") == m)
            prevu = sum(r["montant"] for r in proj if r["date"].to_period("M") == m)
            mois.append({"mois": str(m), "recu": _r(recu), "prevu": _r(prevu), "futur": m > t.to_period("M")})

        qty: dict[str, float] = {}
        cost: dict[str, float] = {}
        for a in self.accounts.values():
            for isin, p in a.positions.items():
                qty[isin] = qty.get(isin, 0.0) + p["qty"]
                cost[isin] = cost.get(isin, 0.0) + p["cost"]

        def price(isin):
            v = self.P[isin].get(t) if isin in self.P else None
            return None if v is None or pd.isna(v) else float(v)

        titres: dict[str, dict] = {}
        for r in recs + proj:
            titres.setdefault(r["isin"] or f"_{r['compte']}", {"isin": r["isin"], "nom": name(r["isin"], r["compte"]), "recu_12m": 0.0, "a_venir_12m": 0.0, "recu_total": 0.0})
        for r in recs:
            g = titres[r["isin"] or f"_{r['compte']}"]
            g["recu_total"] += r["montant"]
            if r["date"] > y1:
                g["recu_12m"] += r["montant"]
        for r in proj:
            titres[r["isin"] or f"_{r['compte']}"]["a_venir_12m"] += r["montant"]
        rows = []
        for g in titres.values():
            i = g["isin"]
            val = qty.get(i, 0.0) * price(i) if i and price(i) is not None else None
            c = cost.get(i) if i else None
            rows.append({**{k: (_r(v) if isinstance(v, float) else v) for k, v in g.items()},
                         "valeur": _r(val),
                         "rendement": _r(g["a_venir_12m"] / val * 100) if val else None,
                         "rendement_prix_revient": _r(g["a_venir_12m"] / c * 100) if c else None})
        rows.sort(key=lambda r: -(r["a_venir_12m"] or 0) - (r["recu_12m"] or 0) / 1000)

        titres_val = sum(q * price(i) for i, q in qty.items() if price(i) is not None)
        a_venir = sum(r["montant"] for r in proj)
        par_annee: dict[int, float] = {}
        for r in recs:
            par_annee[r["date"].year] = par_annee.get(r["date"].year, 0.0) + r["montant"]
        return {
            "recu_12m": _r(sum(r["montant"] for r in recs if r["date"] > y1)),
            "recu_total": _r(sum(r["montant"] for r in recs)),
            "a_venir_12m": _r(a_venir),
            "par_mois": round(a_venir / 12, 2),
            "valeur_titres": _r(titres_val),
            "rendement_portefeuille": _r(a_venir / titres_val * 100) if titres_val else None,
            "par_annee": [{"annee": y, "montant": _r(v)} for y, v in sorted(par_annee.items())],
            "mois": mois,
            "titres": rows,
            "prochains": [{"date": r["date"].date().isoformat(), "nom": name(r["isin"], r["compte"]), "compte": r["compte"],
                           "montant": _r(r["montant"])} for r in sorted(proj, key=lambda r: r["date"])][:8],
        }

    # ------------------------------------------------------------------ fiscalité latente
    PFU, PS, PS_AV, IR_AV8, AV_ABATTEMENT = 0.314, 0.186, 0.172, 0.075, 4600.0

    def taxes(self) -> dict:
        """Impôt estimé si tout était vendu aujourd'hui (taux 2026, personne seule, sans option barème).

        Plus-value latente = valeur - versements nets (dépôts, retraits, versements implicites)."""
        rows = []
        for a in self.accounts.values():
            if a.is_liability:
                continue
            v = float(a.value.get(self.today, 0.0))
            if abs(v) < 0.005:
                continue
            gain = v - float(a.ext_flows.sum()) if a.kind == "operations" else None
            opened = a.info.get("date_ouverture")
            if (opened is None or (isinstance(opened, float) and pd.isna(opened))) and a.ops:
                opened = a.ops[0]["date"]
            age = (self.today - pd.Timestamp(opened)).days / 365.25 if opened else None
            typ, rate, regime, note = a.type, None, "Non estimé", None
            if typ in ("Livret A", "LDDS", "LEP", "Livret Jeune", "Compte courant"):
                rate, regime = 0.0, "Exonéré"
            elif typ in ("PEL", "CEL"):
                rate, regime = 0.0, "Intérêts déjà imposés chaque année"
            elif typ in ("CTO", "Crypto"):
                rate, regime = self.PFU, "Flat tax 31,4 %"
            elif typ == "PEA":
                if age is not None and age >= 5:
                    rate, regime = self.PS, "Prélèvements sociaux 18,6 % (plus de 5 ans)"
                else:
                    rate, regime = self.PFU, "Flat tax 31,4 % (moins de 5 ans)"
                    if age is not None:
                        note = f"5 ans le {(pd.Timestamp(opened) + pd.DateOffset(years=5)).date().isoformat()}"
                    else:
                        note = "Date d'ouverture à saisir dans Comptes"
            elif typ == "Assurance-vie":
                if age is not None and age >= 8:
                    rate, regime = None, "17,2 % + 7,5 % au-delà de 4 600 € (plus de 8 ans)"
                else:
                    rate, regime = 0.30, "30 % (moins de 8 ans)"
            elif typ in ("PEE", "PERCOL"):
                rate, regime = self.PS, "Prélèvements sociaux 18,6 % à la sortie"
            elif typ == "PER":
                regime, note = "Dépend de la sortie (capital ou rente)", "Non estimé"
            impot = None
            if gain is not None:
                g = max(0.0, gain)
                if typ == "Assurance-vie" and age is not None and age >= 8:
                    impot = g * self.PS_AV + max(0.0, g - self.AV_ABATTEMENT) * self.IR_AV8
                elif rate is not None:
                    impot = g * rate
            elif rate == 0.0:
                impot = 0.0
            elif rate is not None:
                note = "Plus-value inconnue : compte suivi par soldes"
            rows.append({"id": a.id, "compte": a.nom, "type": typ, "valeur": _r(v), "plus_value": _r(gain),
                         "regime": regime, "taux": _r(rate * 100, 1) if rate is not None else None,
                         "impot": _r(impot), "net": _r(v - impot) if impot is not None else None, "note": note})
        rows.sort(key=lambda r: -(r["impot"] or 0))
        known = [r for r in rows if r["impot"] is not None]
        tot_v = sum(r["valeur"] for r in rows)
        tot_i = sum(r["impot"] for r in known)
        return {"valeur": _r(tot_v), "impot": _r(tot_i), "net": _r(tot_v - tot_i),
                "taux_moyen": _r(tot_i / sum(r["valeur"] for r in known) * 100) if known and sum(r["valeur"] for r in known) else None,
                "non_estime": len(rows) - len(known), "comptes": rows}

    # ------------------------------------------------------------------ rééquilibrage
    def rebalance(self, versement: float | None = None) -> dict:
        """Écart à l'allocation cible et répartition du prochain versement, sans rien vendre.

        Le versement comble d'abord les classes sous leur cible ; s'il en reste, il suit la cible."""
        tg = self.t.get("allocation_cible")
        targets: dict[str, float] = {}
        if tg is not None and len(tg):
            labels = {v.lower(): v for v in CLASS_LABEL.values()} | {"liquidités": "Liquidités", "livrets": "Livrets"}
            for r in tg.to_dict("records"):
                raw = str(r.get("classe") or "").strip()
                if not raw or r.get("part_cible") is None or pd.isna(r.get("part_cible")):
                    continue
                k = CLASS_LABEL.get(raw.lower()) or labels.get(raw.lower()) or raw
                targets[k] = targets.get(k, 0.0) + float(r["part_cible"])
        obj = self.t.get("objectifs", pd.DataFrame())
        planned = float(pd.to_numeric(obj.get("versement_mensuel", pd.Series(dtype=float)), errors="coerce").fillna(0).sum()) if len(obj) else 0.0
        if versement is None:
            versement = planned if planned > 0 else (self.hyp_num("solde_mensuel_prevu", 0.0) or 0.0)
        cur = {r["nom"]: float(r["valeur"]) for r in self.allocation()["classes"] if r["valeur"] and r["valeur"] > 0}
        total = sum(cur.values())
        if not targets:
            return {"cible_definie": False, "versement": _r(versement), "total": _r(total), "lignes": []}
        s_t = sum(targets.values())
        note = None
        if abs(s_t - 1) > 0.005:
            note = f"Les parts cibles font {s_t * 100:.0f} % : elles sont ramenées à 100 %."
            targets = {k: v / s_t for k, v in targets.items()}
        after = total + versement
        keys = sorted(targets, key=lambda k: -targets[k]) + sorted((k for k in cur if k not in targets), key=lambda k: -cur[k])
        gaps = {k: max(0.0, targets.get(k, 0.0) * after - cur.get(k, 0.0)) for k in keys}
        G = sum(gaps.values())
        if G >= versement and G > 0:
            put = {k: versement * gaps[k] / G for k in keys}
        else:
            put = {k: gaps[k] + (versement - G) * targets.get(k, 0.0) for k in keys}
        rows = []
        for k in keys:
            c = cur.get(k, 0.0)
            part = c / total * 100 if total else 0.0
            cible = targets.get(k, 0.0) * 100
            rows.append({"classe": k, "valeur": _r(c), "part": _r(part, 1), "cible": _r(cible, 1), "ecart": _r(part - cible, 1),
                         "a_placer": _r(put[k]), "part_apres": _r((c + put[k]) / after * 100, 1) if after else None})
        return {"cible_definie": True, "versement": _r(versement), "total": _r(total), "note": note,
                "ecart_max": _r(max(abs(r["ecart"]) for r in rows), 1) if rows else None, "lignes": rows}

    def credits(self) -> list[dict]:
        out = []
        cr = self.t.get("credits", pd.DataFrame())
        for r in cr.to_dict("records"):
            out.append({"id_compte": r["id_compte"], "montant": r["montant"], "taux": r["taux"],
                        "duree_mois": r["duree_mois"],
                        "crd": _r(credit_crd(r["montant"], r["taux"], int(r["duree_mois"]), r["date_debut"], self.today)),
                        "lignes": credit_schedule(r["montant"], r["taux"], int(r["duree_mois"]), r["date_debut"])})
        return out
