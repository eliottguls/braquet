import { Link, useNavigate, useParams } from 'react-router-dom'
import { useApi, useApp, fmtEur, fmtNum, fmtPct, fmtDate, periodLong } from '../lib.js'
import { PeriodChips, Delta, ErrorBox } from '../components/ui.jsx'
import { PriceChart } from '../components/charts.jsx'

const TYPE = { achat: 'Achat', vente: 'Vente', dividende: 'Dividende' }

// Fiche d'un titre : cours, prix de revient moyen dans le temps, achats et ventes, comptes qui le détiennent.
export default function Titre() {
  const { isin } = useParams()
  const nav = useNavigate()
  const { period } = useApp()
  const { data: t, error, loading } = useApi(`/api/securities/${encodeURIComponent(isin)}?period=${period}`)
  return (
    <>
      <div className="topbar">
        <div className="row" style={{ minWidth: 0 }}>
          <button type="button" className="icon-btn" onClick={() => nav(-1)} aria-label="Retour">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><path d="M15 5l-7 7 7 7" /></svg>
          </button>
          <h1 style={{ minWidth: 0 }}>{t?.nom || isin}</h1>
        </div>
        <PeriodChips />
      </div>
      <ErrorBox error={error} />
      {t && (
        <div className={'stack' + (loading ? ' loading' : '')}>
          <section className="hero-block">
            <div className="hero-label">{[t.ticker, t.isin, t.classe].filter(Boolean).join(', ')}</div>
            <div className="hero num">{fmtEur(t.prix_actuel, 2)}</div>
            <div className="row"><Delta pct={t.perf_periode} /><span className="muted small">cours {periodLong(period)}</span></div>
            <div style={{ marginTop: 16 }}><PriceChart data={t.serie} ops={t.operations} /></div>
          </section>
          <div className="kpis">
            <div className="kpi"><div className="muted small">Quantité</div><div className="v num">{fmtNum(t.quantite)}</div></div>
            <div className="kpi"><div className="muted small">Valeur</div><div className="v num">{fmtEur(t.valeur)}</div></div>
            <div className="kpi"><div className="muted small">Prix de revient moyen</div><div className="v num">{fmtEur(t.pru, 2)}</div><div className="muted small">frais d'achat inclus</div></div>
            <div className="kpi"><div className="muted small">Plus-value latente</div><div className="v num">{fmtEur(t.plus_value)}</div><div className="small"><Delta pct={t.plus_value_pct} /></div></div>
            {t.dividendes > 0 && <div className="kpi"><div className="muted small">Dividendes reçus</div><div className="v num">{fmtEur(t.dividendes, 2)}</div></div>}
          </div>
          {t.comptes?.length > 0 && (
            <section className="card">
              <h2>Détenu sur</h2>
              <div className="row">{t.comptes.map((c) => <Link key={c.id} to={`/compte/${encodeURIComponent(c.id)}`} className="pill flat">{c.nom} : {fmtNum(c.quantite)}</Link>)}</div>
            </section>
          )}
          <section className="card table-wrap">
            <h2>Opérations</h2>
            {t.operations.length ? (
              <table className="data">
                <thead><tr><th>Date</th><th>Type</th><th className="hide-sm">Compte</th><th className="r">Quantité</th><th className="r hide-sm">Prix</th><th className="r">Montant</th></tr></thead>
                <tbody>{t.operations.map((o, i) => (
                  <tr key={i}><td className="num">{fmtDate(o.date)}</td><td>{TYPE[o.type] || o.type}</td><td className="hide-sm">{o.compte}</td>
                    <td className="r">{o.quantite != null ? fmtNum(o.quantite) : '—'}</td><td className="r hide-sm">{o.prix_unitaire != null ? fmtEur(o.prix_unitaire, 2) : '—'}</td>
                    <td className="r">{fmtEur(o.montant, 2)}</td></tr>))}</tbody>
              </table>
            ) : <div className="muted small">Aucune opération sur ce titre.</div>}
          </section>
          <p className="muted small">Plus haut {periodLong(period)} : {fmtEur(t.plus_haut, 2)}, plus bas : {fmtEur(t.plus_bas, 2)}. Source du cours : {t.source_prix || '—'}.</p>
        </div>
      )}
    </>
  )
}
