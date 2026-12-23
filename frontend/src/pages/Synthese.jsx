import { Link } from 'react-router-dom'
import { useApi, useApp, fmtEur, fmtPct, periodLong, colorOf, tone } from '../lib.js'
import { PeriodChips, Delta, Empty, ErrorBox, Ticks, IconDot } from '../components/ui.jsx'
import { EvolutionChart, Donut, Sparkline } from '../components/charts.jsx'

const VIEWS = { net: 'Patrimoine net', brut: 'Patrimoine brut', financier: 'Patrimoine financier' }

export default function Synthese() {
  const { period, view, setView, status } = useApp()
  const { data, error, loading } = useApi(`/api/summary?view=${view}&period=${period}`)
  if (status && !status.donnees) return <><Top view={view} setView={setView} /><Empty /></>
  return (
    <>
      <Top view={view} setView={setView} />
      <ErrorBox error={error} />
      {data && (
        <div className={'stack' + (loading ? ' loading' : '')}>
          {data.alertes?.length > 0 && <div className="alert">{data.alertes.join(' ')}</div>}
          <section className="hero-block" aria-label={VIEWS[view]}>
            <div className="hero-label">{VIEWS[view]}</div>
            <div className="hero num">{fmtEur(data.total)}</div>
            <div className="row">
              {data.variation.plus_value != null
                ? <><Delta value={data.variation.plus_value} pct={data.variation.plus_value_pct} /><span className="muted small">plus-value {periodLong(period)}, versements exclus</span></>
                : <><Delta value={data.variation.variation} pct={data.variation.variation_pct} /><span className="muted small">variation {periodLong(period)}, versements inclus</span></>}
            </div>
            <div style={{ marginTop: 16 }}><EvolutionChart data={data.serie} /></div>
          </section>

          <div className="grid3">
            <section className="card">
              <div className="card-title"><h2>Répartition</h2><Link to="/analyse" className="muted small">Détail</Link></div>
              <Donut rows={data.repartition.classes.slice(0, 6)} kind="classe" size={130} vertical />
            </section>
            <section className="card">
              <div className="card-title"><h2>Objectifs</h2><Link to="/objectifs" className="muted small">Tous</Link></div>
              {data.objectifs.length === 0 && <div className="muted small">Aucun objectif dans l'Excel.</div>}
              {data.objectifs.map((g) => (
                <div key={g.poche} style={{ marginBottom: 8 }}>
                  <div className="spread small"><span>{g.nom}</span><span className="muted num">{g.progression != null ? `${Math.round(g.progression)} %` : '—'}</span></div>
                  <Ticks pct={g.progression} n={36} />
                </div>
              ))}
            </section>
            <section className="card">
              <div className="card-title"><h2>Performance</h2><span className="muted small">{periodLong(period)}</span></div>
              <div className="kpis">
                <div className="kpi"><div className="muted small">Mes placements</div><div className={'v num ' + tone(data.performance.twr)} style={{ color: tone(data.performance.twr) === 'down' ? 'var(--down)' : tone(data.performance.twr) === 'up' ? 'var(--up)' : undefined }}>{fmtPct(data.performance.twr)}</div></div>
                <div className="kpi"><div className="muted small">{data.performance.indice || 'Indice'}</div><div className="v num">{fmtPct(data.performance.indice_perf)}</div></div>
              </div>
              <p className="muted small" style={{ marginBottom: 0 }}>Rendement pondéré dans le temps des comptes investis, comparé à l'indice de référence.</p>
            </section>
          </div>

          <section>
            <div className="group-head"><h3>Par catégorie</h3><span className="muted small">variation {periodLong(period)}</span></div>
            {data.categories.map((c) => (
              <Link key={c.categorie} to="/patrimoine" className="list-row">
                <IconDot label={c.categorie} color={colorOf('categorie', c.categorie)} />
                <div><div style={{ fontWeight: 600 }}>{c.categorie}</div><div className="muted small">{c.comptes} compte{c.comptes > 1 ? 's' : ''}</div></div>
                <div className="spark"><Sparkline data={c.serie} /></div>
                <div className="right"><div className="num" style={{ fontWeight: 650 }}>{fmtEur(c.valeur)}</div><div className="small"><Delta value={c.variation} /></div></div>
              </Link>
            ))}
          </section>
        </div>
      )}
    </>
  )
}

function Top({ view, setView }) {
  return (
    <div className="topbar">
      <select className="select" value={view} onChange={(e) => setView(e.target.value)} aria-label="Vue du patrimoine">
        {Object.entries(VIEWS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
      </select>
      <div className="row top-actions">
        <PeriodChips />
        <Link to="/bilan" className="btn">Bilan PDF</Link>
      </div>
    </div>
  )
}
