import { Link, useNavigate, useParams } from 'react-router-dom'
import { useApi, useApp, fmtEur, fmtNum, fmtPct, fmtDate, periodLong } from '../lib.js'
import { Montant, PeriodChips, Delta, ErrorBox } from '../components/ui.jsx'
import { BarList, PriceChart } from '../components/charts.jsx'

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
            <Montant as="div" id={`titre-${t.isin}`} className="hero num" value={t.prix_actuel} dec={2} />
            <div className="row"><Delta pct={t.perf_periode} /><span className="muted small">{period === 'TOUT' && t.serie?.length ? `depuis le ${fmtDate(t.serie[0].d)}` : periodLong(period)}</span></div>
            <div style={{ marginTop: 16 }}><PriceChart data={t.serie} ops={t.operations} /></div>
          </section>
          <div className="kpis">
            <div className="kpi"><div className="muted small">Quantité</div><div className="v num">{fmtNum(t.quantite)}</div></div>
            <div className="kpi"><div className="muted small">Valeur</div><div className="v num">{fmtEur(t.valeur)}</div></div>
            <div className="kpi"><div className="muted small">Ton prix d'achat moyen</div><div className="v num">{fmtEur(t.pru, 2)}</div><div className="muted small">frais d'achat inclus</div></div>
            <div className="kpi"><div className="muted small">{t.plus_value >= 0 ? 'Tu gagnes' : 'Tu perds'}</div><div className="v num">{fmtEur(t.plus_value)}</div><div className="small"><Delta pct={t.plus_value_pct} /></div></div>
            {t.dividendes > 0 && <div className="kpi"><div className="muted small">Dividendes reçus</div><div className="v num">{fmtEur(t.dividendes, 2)}</div></div>}
          </div>
          {t.contenu && (
            <section className="card">
              <h2>Ce que contient ce fonds</h2>
              <p style={{ marginTop: 0 }}>Il suit l'indice {t.contenu.indice}, soit {t.contenu.entreprises.toLocaleString('fr-FR')} entreprises.{t.contenu.capitalisant && ' Les dividendes sont réinvestis dans le fonds : tu ne les reçois pas sur ton compte.'}{t.ter != null && ` Frais : ${fmtPct(t.ter * 100, false)} par an, déjà déduits du cours.`}</p>
              <div className="grid3">
                {[['Pays', t.contenu.pays], ['Secteurs', t.contenu.secteurs.slice(0, 6)], ['Plus grosses entreprises', t.contenu.top.slice(0, 6)]].map(([l, r]) => <div key={l}><h3 className="small muted">{l}</h3><BarList rows={r} /></div>)}
              </div>
              <p className="muted small" style={{ marginBottom: 0 }}>Source : {t.contenu.source} du {fmtDate(t.contenu.date)}.</p>
            </section>
          )}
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
