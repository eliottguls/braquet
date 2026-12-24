import { useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import PrevuReel, { Classer } from '../components/PrevuReel.jsx'
import { DEMO, useApi, useApp, fmtEur, fmtSigned, fmtDate, colorOf } from '../lib.js'
import { Montant, Empty, ErrorBox, Repli, Skeleton } from '../components/ui.jsx'
import { BudgetSankey, TrendBars } from '../components/charts.jsx'

export function BudgetTabs() {
  return <nav className="chips" aria-label="Budget">{[['/budget', 'Dépenses'], ['/abonnements', 'Abonnements']].map(([to, l]) => <NavLink key={to} to={to} className={({ isActive }) => 'chip' + (isActive ? ' on' : '')}>{l}</NavLink>)}</nav>
}

const nomMois = (m, annee = true) => fmtDate(m + '-01', { month: 'long', ...(annee ? { year: 'numeric' } : {}) })
const NOM = (c) => (c === 'À catégoriser' ? 'À classer' : c)

export default function Budget() {
  const { status } = useApp()
  const [mois, setMois] = useState(null)
  const [cat, setCat] = useState(null)
  const [tout, setTout] = useState(false)
  const { data: b, error, loading } = useApi(`/api/budget${mois ? `?mois=${mois}` : ''}`)
  const { data: c } = useApi('/api/conseils')
  const top = (x) => <div className="topbar"><h1>Budget</h1><BudgetTabs />{x}</div>
  if (status && !status.donnees) return <>{top()}<Empty /></>
  if (!b) return <>{top()}{error ? <ErrorBox error={error} /> : <Skeleton hero />}</>
  if (b.vide) return (
    <>{top()}
      <div className="card empty"><h2>Aucune dépense pour le moment</h2>
        <p className="muted">Relie ton compte courant : tes dépenses arrivent ici toutes seules.</p>
        <Link to="/banque" className="btn primary">Relier ma banque</Link></div>
      {!DEMO && <div style={{ marginTop: 16 }}><PrevuReel /></div>}
    </>)
  const months = b.mois_disponibles, idx = months.indexOf(b.mois)
  const set = (m) => { if (m) { setMois(m); setCat(null); setTout(false) } }
  const p = b.precedent
  const ecart = p ? b.depenses - p.depenses : null
  const max = Math.max(1, ...b.categories.map((x) => Math.max(x.valeur, x.precedent || 0)))
  const tx = b.transactions.filter((t) => !cat || t.categorie === cat)
  const vus = tout || cat ? tx : tx.slice(0, 8)
  const encours = c && !c.vide && b.mois === new Date().toLocaleDateString('sv').slice(0, 7)
  return (
    <>
      {top(
        <div className="month-nav" role="group" aria-label="Mois">
          <button className="btn" onClick={() => set(months[idx - 1])} disabled={idx <= 0} aria-label="Mois précédent">‹</button>
          <select className="select" value={b.mois} onChange={(e) => set(e.target.value)} aria-label="Choisir le mois">
            {[...months].reverse().map((m) => <option key={m} value={m}>{nomMois(m)}</option>)}
          </select>
          <button className="btn" onClick={() => set(months[idx + 1])} disabled={idx >= months.length - 1} aria-label="Mois suivant">›</button>
        </div>)}
      <ErrorBox error={error} />
      <div className={'home' + (loading ? ' loading' : '')}>
        <section className="home-main" aria-label="Dépenses du mois">
          <div className="muted">Dépensé en {nomMois(b.mois)}</div>
          <Montant as="div" id="depenses" className="big num" value={b.depenses} />
          {p && <div className="change">{Math.abs(ecart) < 1 ? 'Autant' : <><strong className={'num ' + (ecart > 0 ? 'down' : 'up')}>{fmtEur(Math.abs(ecart))} de {ecart > 0 ? 'plus' : 'moins'}</strong></>} qu'en {nomMois(p.mois, false)}{p.meme_date ? ' à la même date' : ''}</div>}
          <dl className="origin">
            <div><dt>Reçu</dt><dd className="num">{fmtEur(b.revenus)}</dd></div>
            <div><dt>Mis de côté</dt><dd className="num">{fmtEur(b.epargne || 0)}</dd></div>
            <div><dt>{b.restant >= 0 ? 'Il reste' : p?.meme_date ? 'Solde du mois à ce jour' : 'Il manque'}</dt><dd className="num">{fmtEur(b.restant < 0 && !p?.meme_date ? -b.restant : b.restant)}</dd></div>
          </dl>
          <h2 style={{ marginTop: 28 }}>Où part ton argent</h2>
          {b.categories.map((x) => (
            <button key={x.nom} className={'cat-row' + (cat === x.nom ? ' on' : '')} aria-pressed={cat === x.nom} onClick={() => setCat(cat === x.nom ? null : x.nom)}>
              <span className="spread"><b>{NOM(x.nom)}</b><b className="num">{fmtEur(x.valeur)}</b></span>
              <span className="cat-bar"><i style={{ width: `${x.valeur / max * 100}%`, background: colorOf('budget', x.nom) }} />{x.precedent > 0 && <em style={{ left: `${x.precedent / max * 100}%` }} />}</span>
              <small className="spread"><span>{x.transactions} paiement{x.transactions > 1 ? 's' : ''}</span>{x.precedent != null && <span className="num">{fmtSigned(x.valeur - x.precedent)}</span>}</small>
            </button>))}
          {p && b.categories.length > 0 && <p className="muted small">Le trait marque {nomMois(p.mois, false)}{p.meme_date ? ', à la même date' : ''}. Touche une catégorie pour voir ses paiements.</p>}
        </section>

        <section className="home-money">
          <div className="card-title"><h2>{cat ? NOM(cat) : 'Derniers mouvements'}</h2>{cat && <button className="link plain" onClick={() => setCat(null)}>Tout afficher</button>}</div>
          {tx.length === 0 && <p className="muted">Aucun paiement ce mois-ci.</p>}
          {vus.map((t, i) => (
            <div key={i} className="money-row tx"><i style={{ background: colorOf('budget', t.categorie) }} />
              <span className="grow"><b title={t.libelle}>{t.nom}</b><span className="tx-sub"><small>{fmtDate(t.date, { day: 'numeric', month: 'short' })}, {NOM(t.sous_categorie || t.categorie)}</small>{!DEMO && <Classer t={t} />}</span></span>
              <b className={'num ' + (t.montant > 0 ? 'up' : '')}>{t.montant > 0 ? '+' : ''}{fmtEur(t.montant, 2)}</b></div>))}
          {vus.length < tx.length && <button className="btn" style={{ width: '100%', marginTop: 12 }} onClick={() => setTout(true)}>Voir les {tx.length} mouvements</button>}
        </section>

        <aside className="home-side">
          {encours && <section className="card"><h2>Fin de mois estimée</h2><Montant as="div" id="fin-mois" className="mid num" value={c.solde_fin_mois} />
            <div style={{ marginTop: 8 }}>{[['Sur tes comptes courants', c.solde], ['Revenus attendus', c.entrees_prevues], ['Paiements réguliers', -c.sorties_prevues], [`Dépenses courantes, ${c.jours_restants} j`, -c.depenses_courantes]].filter(([, v]) => Math.abs(v) > 0.5).map(([l, v]) => <div key={l} className="spread small" style={{ padding: '5px 0' }}><span className="muted">{l}</span><span className="num">{fmtEur(v)}</span></div>)}</div>
            <small>Estimation d'après tes 6 derniers mois.</small></section>}
          {!DEMO && b.a_classer.length > 0 && <AClasser b={b} />}
          <Link to="/abonnements" className="card tap"><h2>Abonnements et factures</h2><div className="mid num">{fmtEur(b.abonnements_total, 2)}</div><small>par mois, {b.abonnements.length} paiement{b.abonnements.length > 1 ? 's réguliers' : ' régulier'}</small><span className="link">Voir le calendrier</span></Link>
        </aside>
      </div>

      <div className="stack" style={{ marginTop: 28 }}>
        {!DEMO && <Repli titre="Prévu et réel" texte="Ton budget pour chaque poste, par lieu de vie"><PrevuReel mois={b.mois} nu /></Repli>}
        <Repli titre="Du revenu aux dépenses" texte={`Le trajet de ton argent en ${nomMois(b.mois)}`}><BudgetSankey data={b.flux} /></Repli>
        <Repli titre="Sur 12 mois" texte="Reçu, dépensé et mis de côté"><TrendBars data={b.tendance} /></Repli>
      </div>
    </>
  )
}

function AClasser({ b }) {
  const [n, setN] = useState(4)
  return (
    <section className="card">
      <h2>{b.a_classer_total} à classer</h2>
      <p className="muted small" style={{ marginTop: 0 }}>Classe un marchand une fois : tous ses paiements suivent, passés et futurs.</p>
      {b.a_classer.slice(0, n).map((g) => (
        <div key={g.libelle} className="todo"><span className="spread"><b className="grow">{g.nom}</b><span className="num">{fmtEur(g.montant)}</span></span>
          <small>{g.nb} fois en 12 mois</small><Classer t={g} /></div>))}
      {n < b.a_classer.length && <button className="link plain" onClick={() => setN(n + 6)}>En voir plus</button>}
    </section>
  )
}
