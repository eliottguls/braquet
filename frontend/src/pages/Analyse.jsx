import { useApi, useApp, fmtEur, fmtPct, periodLong, colorOf } from '../lib.js'
import { PeriodChips, Empty, ErrorBox } from '../components/ui.jsx'
import { CompareChart, Donut, MonthBars } from '../components/charts.jsx'

export default function Analyse() {
  const { period, status } = useApp()
  const { data, error, loading } = useApi(`/api/analysis?period=${period}`)
  if (status && !status.donnees) return <><div className="topbar"><h1>Analyse</h1></div><Empty /></>
  const p = data?.portefeuille
  return (
    <>
      <div className="topbar"><h1>Analyse</h1><PeriodChips /></div>
      <ErrorBox error={error} />
      {data && (
        <div className={'stack' + (loading ? ' loading' : '')}>
          <section className="card">
            <div className="card-title"><h2>Performance des placements</h2><span className="muted small">{periodLong(period)}</span></div>
            <div className="kpis" style={{ marginBottom: 16 }}>
              <div className="kpi"><div className="muted small">Performance (TWR)</div><div className="v num">{fmtPct(p.twr)}</div><div className="muted small">versements exclus</div></div>
              <div className="kpi"><div className="muted small">Rendement annuel (TRI)</div><div className="v num">{fmtPct(p.tri)}</div><div className="muted small">selon tes dates de versement</div></div>
              <div className="kpi"><div className="muted small">{p.indice || 'Indice de référence'}</div><div className="v num">{fmtPct(p.indice_perf)}</div><div className="muted small">même période</div></div>
              <div className="kpi"><div className="muted small">Plus-values réalisées</div><div className="v num">{fmtEur(p.plus_values_realisees)}</div><div className="muted small">depuis le début</div></div>
              <div className="kpi"><div className="muted small">Frais payés</div><div className="v num">{fmtEur(p.frais)}</div><div className="muted small">depuis le début</div></div>
            </div>
            <CompareChart data={p.serie} indexName={p.indice} />
          </section>

          <section className="card">
            <div className="card-title"><h2>Performance par classe d'actifs</h2><span className="muted small">évolution des cours {periodLong(period)}, pondérée par tes quantités</span></div>
            {data.classes.length ? (
              <table className="data">
                <thead><tr><th>Classe</th><th className="r">Valeur</th><th className="r">Performance</th></tr></thead>
                <tbody>{data.classes.map((c) => (
                  <tr key={c.classe}><td><i style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 2, background: colorOf('classe', c.classe), marginRight: 8 }} />{c.classe}</td>
                    <td className="r">{fmtEur(c.valeur)}</td><td className="r">{fmtPct(c.perf)}</td></tr>))}
                </tbody>
              </table>
            ) : <div className="muted small">Aucune position cotée.</div>}
          </section>

          <div className="grid2">
            <section className="card"><h2>Par classe d'actifs</h2><Donut rows={data.repartition.classes} kind="classe" size={140} /></section>
            <section className="card"><h2>Par poche</h2><Donut rows={data.repartition.poches} kind="poche" size={140} /></section>
          </div>

          <section className="card">
            <div className="card-title"><h2>Dividendes et intérêts</h2>
              <span className="muted small">{fmtEur(data.dividendes.douze_mois)} sur 12 mois{data.dividendes.rendement != null ? ` · rendement ${fmtPct(data.dividendes.rendement, false)}` : ''}</span></div>
            <MonthBars data={data.dividendes.par_mois} faded={data.dividendes.projection} />
            <p className="muted small" style={{ marginBottom: 0 }}>Barres claires : projection sur 12 mois, en reprenant les versements du même mois l'an dernier.</p>
          </section>

          <section className="card">
            <h2>Versements nets par mois</h2>
            <MonthBars data={data.versements} color="#00a888" />
          </section>
        </div>
      )}
    </>
  )
}
