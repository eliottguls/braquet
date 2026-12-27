import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { DEMO, useApi, useApp, fmtEur, fmtNum, fmtPct, periodLong, colorOf } from '../lib.js'
import { PeriodChips, Montant, Delta, Empty, ErrorBox, IconDot } from '../components/ui.jsx'
import { Sparkline } from '../components/charts.jsx'
import SoldesSaisis from '../components/SoldesSaisis.jsx'

export default function Patrimoine() {
  const { status } = useApp()
  // dans l'adresse : la page est reconstruite après chaque changement de données
  const [params, setParams] = useSearchParams()
  const vue = params.get('vue'), tab = ['positions', ...(DEMO ? [] : ['soldes'])].includes(vue) ? vue : 'comptes'
  const setTab = (t) => setParams(t === 'comptes' ? {} : { vue: t }, { replace: true })
  return (
    <>
      <div className="topbar"><h1>Patrimoine</h1><PeriodChips /></div>
      {status && !status.donnees ? <Empty /> : (
        <>
          <div className="tabs" role="tablist">
            <button role="tab" aria-selected={tab === 'comptes'} className={'tab' + (tab === 'comptes' ? ' on' : '')} onClick={() => setTab('comptes')}>Actifs et passifs</button>
            <button role="tab" aria-selected={tab === 'positions'} className={'tab' + (tab === 'positions' ? ' on' : '')} onClick={() => setTab('positions')}>Positions</button>
            {!DEMO && <button role="tab" aria-selected={tab === 'soldes'} className={'tab' + (tab === 'soldes' ? ' on' : '')} onClick={() => setTab('soldes')}>Soldes saisis</button>}
          </div>
          {tab === 'comptes' ? <Comptes /> : tab === 'soldes' ? <SoldesSaisis /> : <Positions />}
        </>
      )}
    </>
  )
}

function Comptes() {
  const { period } = useApp()
  const { data, error, loading } = useApi(`/api/accounts?period=${period}`)
  return (
    <div className={loading ? 'loading' : ''}>
      <ErrorBox error={error} />
      {data && <div className="entete"><div className="muted">Patrimoine net</div><Montant as="div" id="patrimoine" className="big num" value={data.total} /></div>}
      {data?.groupes.map((g) => (
        <section key={g.categorie}>
          <div className="group-head"><h3>{g.categorie}</h3><span className="num" style={{ fontWeight: 650 }}>{fmtEur(g.total)}</span></div>
          {g.comptes.map((a) => (
            <Link key={a.id} to={`/compte/${encodeURIComponent(a.id)}`} className="list-row">
              <IconDot label={a.nom} color={colorOf('categorie', a.categorie)} />
              <div>
                <div style={{ fontWeight: 600 }}>{a.nom}</div>
                <div className="muted small">{[a.type, a.etablissement, a.poche && `poche ${a.poche}`].filter(Boolean).join(' · ')}</div>
              </div>
              <div className="spark"><Sparkline data={a.serie} /></div>
              <div className="right">
                <div className="num" style={{ fontWeight: 650 }}>{fmtEur(a.valeur)}</div>
                <div className="small">
                  {a.plus_value != null
                    ? <span title={`Plus-value ${periodLong(period)}, versements exclus`}><Delta value={a.plus_value} pct={a.plus_value_pct} /></span>
                    : <span title={`Variation ${periodLong(period)}, versements inclus`}><Delta value={a.variation} /></span>}
                </div>
              </div>
            </Link>
          ))}
        </section>
      ))}
    </div>
  )
}

function Positions() {
  const { period } = useApp()
  const { data, error, loading } = useApi(`/api/positions?period=${period}`)
  const [closed, setClosed] = useState({})
  if (data && !data.groupes.length) return <div className="card muted">Aucune position : ajoute des achats dans l'onglet Opérations de l'Excel.</div>
  return (
    <div className={'stack' + (loading ? ' loading' : '')}>
      <ErrorBox error={error} />
      {data?.groupes.map((g) => (
        <section key={g.classe} className="card">
          <button className="spread" style={{ width: '100%', background: 'none', border: 0, cursor: 'pointer', padding: 0 }}
            aria-expanded={!closed[g.classe]} onClick={() => setClosed((c) => ({ ...c, [g.classe]: !c[g.classe] }))}>
            <span className="row"><span aria-hidden="true">{closed[g.classe] ? '▸' : '▾'}</span><strong>{g.classe}</strong><span className="muted small">{g.positions.length} position{g.positions.length > 1 ? 's' : ''}</span></span>
            <span className="row"><span className="num" style={{ fontWeight: 650 }}>{fmtEur(g.total)}</span><Delta pct={g.variation_periode_pct} /></span>
          </button>
          {!closed[g.classe] && (
            <div className="table-wrap" style={{ marginTop: 12 }}>
              <table className="data">
                <thead><tr>
                  <th>Nom</th><th className="hide-sm">Comptes</th><th className="r hide-sm">Quantité</th><th className="r hide-sm">PRU</th><th className="r hide-sm">Prix actuel</th>
                  <th className="r">Valeur</th><th className="r"><span className="lbl-long">Plus-value depuis l'achat</span><span className="lbl-short">Plus-value</span></th><th className="r hide-sm">Cours {periodLong(period)}</th>
                </tr></thead>
                <tbody>
                  {g.positions.map((p) => (
                    <tr key={p.isin}>
                      <td><Link to={`/titre/${encodeURIComponent(p.isin)}`} className="sec-link">{p.nom}</Link><div className="muted small">{p.ticker || p.isin}</div></td>
                      <td className="small hide-sm">{p.comptes.map((c) => <Link key={c.id} to={`/compte/${encodeURIComponent(c.id)}`} className="pill flat" style={{ marginRight: 4 }}>{c.nom}</Link>)}</td>
                      <td className="r hide-sm">{fmtNum(p.quantite)}</td>
                      <td className="r hide-sm">{fmtEur(p.pru, 2)}</td>
                      <td className="r hide-sm" title={`Source : ${p.source_prix}`}>{fmtEur(p.prix_actuel, 2)}</td>
                      <td className="r" style={{ fontWeight: 600 }}>{fmtEur(p.valeur)}</td>
                      <td className="r"><Delta value={p.plus_value} pct={p.plus_value_pct} /></td>
                      <td className="r hide-sm">{fmtPct(p.variation_periode_pct)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      ))}
    </div>
  )
}
