import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useApi, useApp, fmtEur, fmtSigned, fmtNum, fmtPct, fmtDate, periodLong } from '../lib.js'
import { Montant, PeriodChips, Delta, ErrorBox } from '../components/ui.jsx'
import { EvolutionChart, Donut } from '../components/charts.jsx'

const TYPES = { 'dépôt': 'Versement', retrait: 'Retrait', achat: 'Achat', vente: 'Vente', dividende: 'Dividende', 'intérêts': 'Intérêts', frais: 'Frais', abondement: 'Abondement' }

export default function Compte() {
  const { id } = useParams()
  const { period } = useApp()
  const { data: a, error, loading } = useApi(`/api/accounts/${encodeURIComponent(id)}?period=${period}`)
  const [tab, setTab] = useState('apercu')
  const tabs = [['apercu', 'Aperçu'], ['positions', 'Positions'], ['historique', 'Historique'], ['analyse', 'Analyse']]
  if (a?.passif) tabs.splice(1, 3, ['echeancier', 'Échéancier'])
  return (
    <>
      <div className="topbar">
        <div><Link to="/patrimoine" className="back">← Patrimoine</Link><h1>{a?.nom || id}</h1>
          {a && <div className="muted small">{[a.type, a.etablissement, a.poche && `poche ${a.poche}`].filter(Boolean).join(' · ')}</div>}</div>
        <PeriodChips />
      </div>
      <ErrorBox error={error} />
      {a && (
        <div className={loading ? 'loading' : ''}>
          <div className="tabs" role="tablist">
            {tabs.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} className={'tab' + (tab === k ? ' on' : '')} onClick={() => setTab(k)}>{l}</button>)}
          </div>
          {tab === 'apercu' && (
            <section className="card">
              <div className="hero-label">{a.passif ? 'Capital restant dû' : 'Valeur du compte'}</div>
              <Montant as="div" id={`compte-${a.id}`} className="hero num" value={a.passif ? -a.valeur : a.valeur} dec={2} />
              <div className="row">
                {a.plus_value != null
                  ? <><Delta value={a.plus_value} pct={a.plus_value_pct} dec={2} /><span className="muted small">{period === 'TOUT' && a.serie?.length ? `depuis le ${fmtDate(a.serie[0].d)}` : periodLong(period)}, hors versements</span></>
                  : <><Delta value={a.variation} dec={2} /><span className="muted small">{period === 'TOUT' && a.serie?.length ? `depuis le ${fmtDate(a.serie[0].d)}` : periodLong(period)}</span></>}
              </div>
              <div style={{ marginTop: 16 }}><EvolutionChart data={a.serie} color={a.passif ? '#ea6f7c' : undefined} /></div>
              {a.source === 'soldes' && <p className="muted small">{a.historique === 'operations' ? "Solde d'aujourd'hui donné par ta banque ; les jours passés sont recalculés à partir de tes opérations." : a.historique === 'constant' ? "Pas d'historique : le solde d'aujourd'hui est repris pour le passé." : 'Entre deux soldes connus, la valeur reste au dernier.'}</p>}
            </section>
          )}
          {tab === 'positions' && <PositionsTable a={a} />}
          {tab === 'historique' && <Historique ops={a.operations} />}
          {tab === 'analyse' && <Analyse a={a} period={period} />}
          {tab === 'echeancier' && <Echeancier a={a} />}
        </div>
      )}
    </>
  )
}

function PositionsTable({ a }) {
  if (!a.positions.length) return <div className="card muted">Aucune position sur ce compte.</div>
  const tot = a.positions.reduce((s, p) => s + (p.valeur || 0), 0)
  const cost = a.positions.reduce((s, p) => s + (p.prix_de_revient || 0), 0)
  return (
    <section className="card table-wrap">
      <table className="data">
        <thead><tr><th>Nom</th><th className="r hide-sm">Quantité</th><th className="r hide-sm">PRU</th><th className="r hide-sm">Prix de revient</th><th className="r hide-sm">Prix actuel</th><th className="r">Valeur</th><th className="r">Plus-value</th></tr></thead>
        <tbody>
          {a.positions.map((p) => (
            <tr key={p.isin}>
              <td><Link to={`/titre/${encodeURIComponent(p.isin)}`} className="sec-link">{p.nom}</Link><div className="muted small">{p.isin}{p.ter != null ? ` · frais ${fmtPct(p.ter * 100, false)}/an` : ''}</div></td>
              <td className="r hide-sm">{fmtNum(p.quantite)}</td><td className="r hide-sm">{fmtEur(p.pru, 2)}</td><td className="r hide-sm">{fmtEur(p.prix_de_revient, 2)}</td>
              <td className="r hide-sm" title={`Source : ${p.source_prix}`}>{fmtEur(p.prix_actuel, 2)}</td><td className="r">{fmtEur(p.valeur, 2)}</td>
              <td className="r"><Delta value={p.plus_value} pct={p.plus_value_pct} dec={2} /></td>
            </tr>
          ))}
          {a.liquidites != null && Math.abs(a.liquidites) > 0.005 && (
            <tr><td>Liquidités</td><td colSpan={4} className="hide-sm" /><td className="r">{fmtEur(a.liquidites, 2)}</td><td /></tr>
          )}
          <tr className="total"><td>Total</td><td colSpan={2} className="hide-sm" /><td className="r hide-sm">{fmtEur(cost, 2)}</td><td className="hide-sm" /><td className="r">{fmtEur(tot + (a.liquidites || 0), 2)}</td><td className="r"><Delta value={tot - cost} dec={2} /></td></tr>
        </tbody>
      </table>
    </section>
  )
}

function Historique({ ops }) {
  if (!ops?.length) return <div className="card muted">Aucune opération saisie pour ce compte.</div>
  return (
    <section className="card table-wrap">
      <table className="data">
        <thead><tr><th>Date</th><th>Type</th><th>Support</th><th className="r hide-sm">Quantité</th><th className="r hide-sm">Prix</th><th className="r">Montant</th><th className="r hide-sm">Frais</th></tr></thead>
        <tbody>
          {ops.map((o, i) => (
            <tr key={i}>
              <td className="num">{fmtDate(o.date)}</td><td>{TYPES[o.type] || o.type}</td>
              <td>{o.nom || o.libelle || '—'}</td><td className="r hide-sm">{o.quantite != null ? fmtNum(o.quantite) : ''}</td>
              <td className="r hide-sm">{o.prix_unitaire != null ? fmtEur(o.prix_unitaire, 2) : ''}</td><td className="r">{fmtEur(o.montant, 2)}</td><td className="r hide-sm">{o.frais ? fmtEur(o.frais, 2) : ''}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}

function Analyse({ a, period }) {
  const x = a.analyse
  const since = period === 'TOUT' && a.serie?.length ? `depuis le ${fmtDate(a.serie[0].d)}` : periodLong(period)
  const gain = x.versements_nets != null ? a.valeur - x.versements_nets : null
  const total = x.repartition.reduce((t, r) => t + (r.valeur || 0), 0)
  const k = [
    ['Tes placements ont évolué de', fmtPct(x.twr), `${since}, quel que soit le moment de tes versements (TWR)`],
    ['Soit, par an, sur ton argent', fmtPct(x.tri), 'selon tes dates de versement (TRI)'],
    [x.indice === 'CW8.PA' ? 'Un ETF Monde aurait fait' : `${x.indice || 'Indice'} a fait`, fmtPct(x.indice_perf), `${since}, pour comparer`],
    ['Dividendes reçus', fmtEur(x.dividendes, 2), 'depuis le début'],
    ['Frais payés', fmtEur(x.frais, 2), 'courtage et frais connus'],
  ]
  if (x.abondement) k.push(['Abondement reçu', fmtEur(x.abondement, 2), 'compté comme un gain'])
  if (x.versements_deduits > 0.5) k.push(['Versements déduits', fmtEur(x.versements_deduits, 2), 'achats sans versement saisi'])
  return (
    <div className="stack">
      {gain != null && <section className="card">
        <h2>Est-ce que je gagne de l'argent ?</h2>
        <div className="kpis">
          <div className="kpi"><div className="muted small">Tu as versé</div><div className="v num">{fmtEur(x.versements_nets, 2)}</div><div className="muted small">depuis l'ouverture</div></div>
          <div className="kpi"><div className="muted small">Ça vaut aujourd'hui</div><div className="v num">{fmtEur(a.valeur, 2)}</div><div className="muted small">titres et espèces</div></div>
          <div className="kpi"><div className="muted small">{gain >= 0 ? 'Tu as gagné' : 'Tu as perdu'}</div><div className="v num" style={{ color: gain >= 0 ? 'var(--up)' : 'var(--down)' }}>{fmtSigned(gain, 2)}</div><div className="muted small">dont {fmtEur(x.plus_values_realisees, 2)} déjà encaissés par des ventes</div></div>
        </div>
      </section>}
      <section className="card"><h2>Est-ce que mes placements ont monté ?</h2><div className="kpis">{k.map(([l, v, s]) => <div key={l} className="kpi"><div className="muted small">{l}</div><div className="v num">{v}</div><div className="muted small">{s}</div></div>)}</div></section>
      <section className="card"><h2>Répartition du compte</h2><Donut rows={x.repartition.map((r) => ({ ...r, part: total ? Math.round((r.valeur / total) * 1000) / 10 : 0 }))} kind="classe" size={130} /></section>
    </div>
  )
}

function Echeancier({ a }) {
  return (a.echeanciers || []).map((e, i) => (
    <section key={i} className="card table-wrap" style={{ marginBottom: 16 }}>
      <h2>Prêt de {fmtEur(e.montant)} à {fmtPct(e.taux * 100, false)} sur {e.duree_mois} mois</h2>
      <table className="data">
        <thead><tr><th className="hide-sm">N°</th><th>Échéance</th><th className="r">Mensualité</th><th className="r hide-sm">Intérêts</th><th className="r hide-sm">Capital</th><th className="r">Restant dû</th></tr></thead>
        <tbody>{e.lignes.map((l) => (
          <tr key={l.n} style={{ opacity: l.date < new Date().toISOString().slice(0, 10) ? 0.55 : 1 }}>
            <td className="hide-sm">{l.n}</td><td className="num">{fmtDate(l.date)}</td><td className="r">{fmtEur(l.mensualite, 2)}</td>
            <td className="r hide-sm">{fmtEur(l.interets, 2)}</td><td className="r hide-sm">{fmtEur(l.capital, 2)}</td><td className="r">{fmtEur(l.crd, 2)}</td>
          </tr>))}
        </tbody>
      </table>
    </section>
  ))
}
