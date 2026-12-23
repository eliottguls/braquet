import { Link } from 'react-router-dom'
import { useApi, useApp, fmtEur, fmtSigned, fmtPct, fmtDate, periodLong, colorOf, tone } from '../lib.js'
import { PeriodChips, Empty, ErrorBox, Ticks, Skeleton } from '../components/ui.jsx'
import { EvolutionChart, Sparkline } from '../components/charts.jsx'

const VIEWS = { net: 'Patrimoine net', brut: 'Patrimoine brut', financier: 'Patrimoine financier' }
const NOMS = { "Comptes d'investissement": 'Investissements', 'Épargne retraite et salariale': 'Retraite et épargne salariale', 'Comptes bancaires': 'Comptes courants' }

export default function Synthese() {
  const { period, view, setView, status } = useApp()
  const { data: d, error, loading } = useApi(`/api/summary?view=${view}&period=${period}`)
  const { data: c } = useApi('/api/conseils')
  if (status && !status.donnees) return <><div className="topbar"><h1>Synthèse</h1></div><Empty /></>
  if (!d) return error ? <ErrorBox error={error} /> : <Skeleton hero />
  const v = d.variation.variation
  const depuis = period === 'TOUT' ? `depuis le ${fmtDate(d.debut)}` : periodLong(period)
  const o = d.origine
  const parts = [
    [o.epargne >= 0 ? 'Argent mis de côté' : 'Dépensé sur tes comptes', o.epargne],
    // le total depuis l'ouverture d'abord ; la part de la période reste visible, pour que la hausse s'explique
    o.bourse_total != null && [`${o.bourse_total >= 0 ? 'Gagné' : 'Perdu'} en Bourse depuis le début`, o.bourse_total,
      `${fmtSigned(o.bourse)} ${d.performance.debut > d.debut || period === 'TOUT' ? `depuis le ${fmtDate(d.performance.debut)}` : periodLong(period)}`],
    o.credit != null && [o.credit >= 0 ? 'Crédit remboursé' : 'Crédit ajouté', o.credit],
  ].filter(Boolean)
  const cats = [...d.categories].sort((a, b) => a.passif - b.passif || b.valeur - a.valeur)
  const avoirs = cats.filter((x) => !x.passif && x.valeur > 0)
  const total = avoirs.reduce((t, x) => t + x.valeur, 0)
  return (
    <div className={'home' + (loading ? ' loading' : '')}>
      <section className="home-main" aria-label={VIEWS[view]}>
        <select className="view-select" value={view} onChange={(e) => setView(e.target.value)} aria-label="Vue du patrimoine">
          {Object.entries(VIEWS).map(([k, l]) => <option key={k} value={k}>{l}</option>)}
        </select>
        <h1 className="big num">{fmtEur(d.total)}</h1>
        <div className="change"><strong className={'num ' + tone(v)}>{fmtSigned(v)}</strong> {depuis}</div>
        <dl className="origin">{parts.map(([l, x, note]) => <div key={l}><dt>{l}</dt><dd className="num">{fmtSigned(x)}{note && <small>{note}</small>}</dd></div>)}</dl>
        <div className="bleed"><EvolutionChart data={d.serie} height={280} inside label={VIEWS[view]} /></div>
        <PeriodChips />
        {d.reprises?.map((r) => <p key={r.nom} className="muted small">{r.nom} : je ne connais pas sa valeur avant le {fmtDate(r.date)}. La courbe reprend celle de ce jour-là.</p>)}
        {d.historique_estime?.length > 0 && <p className="muted small">Pas d'historique pour {d.historique_estime.join(', ')} : son solde d'aujourd'hui est repris pour le passé.</p>}
        {d.alertes?.length > 0 && <div className="alert" style={{ marginTop: 12 }}>{d.alertes.join(' ')}</div>}
      </section>

      <section className="home-money">
        <div className="card-title"><h2>Où est ton argent</h2><Link to="/patrimoine" className="link">Tous les comptes</Link></div>
        <div className="split" role="img" aria-label={avoirs.map((x) => `${NOMS[x.categorie] || x.categorie} ${Math.round(x.valeur / total * 100)} %`).join(', ')}>
          {avoirs.map((x) => <i key={x.categorie} style={{ flexGrow: x.valeur, background: colorOf('categorie', x.categorie) }} />)}
        </div>
        {cats.map((x) => (
          <Link key={x.categorie} to="/patrimoine" className="money-row">
            <i style={{ background: colorOf('categorie', x.categorie) }} />
            <span className="grow"><b>{NOMS[x.categorie] || x.categorie}</b><small>{x.comptes} compte{x.comptes > 1 ? 's' : ''}{!x.passif && x.valeur > 0 ? `, ${Math.round(x.valeur / total * 100)} % de tes avoirs` : ''}</small></span>
            <span className="spark"><Sparkline data={x.serie} plain /></span>
            <span className="amount num"><b>{fmtEur(x.valeur)}</b><small>{fmtSigned(x.variation)}</small></span>
          </Link>))}
      </section>

      <aside className="home-side">
        <Retenir c={c} d={d} period={period} depuis={depuis} />
        {c && !c.vide && <Link to="/budget" className="card tap">
          <h2>Fin de mois estimée</h2>
          <div className="mid num">{fmtEur(c.solde_fin_mois)}</div>
          <small>sur tes comptes courants, d'après tes habitudes</small>
        </Link>}
        {c?.a_venir?.length > 0 && <section className="card">
          <h2>Prochains paiements</h2>
          {c.a_venir.slice(0, 4).map((e) => (
            <div key={e.nom + e.date} className="pay">
              <span className="date"><b>{Number(e.date.slice(8))}</b><small>{fmtDate(e.date, { month: 'short' })}</small></span>
              <span className="grow"><b>{e.nom}</b><small>{e.type === 'virement' ? 'Vers tes comptes' : e.type === 'revenu' ? 'Revenu régulier' : e.categorie}</small></span>
              <b className={'num ' + (e.sens === 'entree' ? 'up' : '')}>{e.sens === 'entree' ? '+' : ''}{fmtEur(e.montant, e.montant < 100 ? 2 : 0)}</b>
            </div>))}
          <Link to="/abonnements" className="link">Voir le calendrier</Link>
        </section>}
        {d.objectifs.length > 0 && <Link to="/objectifs" className="card tap">
          <h2>Tes projets</h2>
          {d.objectifs.map((g) => (
            <div key={g.poche} style={{ marginBottom: 10 }}>
              <div className="spread"><span>{g.nom}</span><span className="muted num">{g.progression != null ? `${Math.round(g.progression)} %` : 'Sans cible'}</span></div>
              <Ticks pct={g.progression} n={36} />
            </div>))}
        </Link>}
      </aside>
    </div>
  )
}

function Retenir({ c, d, depuis }) {
  const p = d.performance
  const notes = [...(c?.notes || [])].slice(0, 3).map((n) => ({ ...n, fin: `${n.ton === 'bas' ? '+' : ''}${fmtEur(n.montant, Math.abs(n.montant) < 20 ? 2 : 0)}` }))
  if (p.twr != null && p.indice_perf != null) notes.push({ ton: p.twr >= p.indice_perf ? 'haut' : 'neutre', titre: `Tes placements : ${fmtPct(p.twr)}`, texte: `${p.indice === 'CW8.PA' ? 'Un ETF Monde' : p.indice} : ${fmtPct(p.indice_perf)}, ${p.debut && p.debut !== d.debut ? `depuis le ${fmtDate(p.debut)}` : depuis}` })
  if (!notes.length) return null
  const S = { bas: '!', haut: '✓', neutre: 'i' }
  return (
    <section className="card">
      <h2>À retenir</h2>
      {notes.map((n, i) => (
        <div key={i} className="note"><em className={n.ton} aria-hidden="true">{S[n.ton]}</em>
          <span className="grow"><b>{n.titre}</b><small>{n.texte}</small></span>{n.fin && <span className="num">{n.fin}</span>}</div>))}
    </section>
  )
}
