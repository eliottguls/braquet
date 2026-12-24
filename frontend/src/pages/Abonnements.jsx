import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, useApi, useApp, fmtEur, fmtDate, colorOf, DEMO } from '../lib.js'
import { Empty, ErrorBox } from '../components/ui.jsx'
import { BudgetTabs } from './Budget.jsx'

const JOURS = ['lun.', 'mar.', 'mer.', 'jeu.', 'ven.', 'sam.', 'dim.']
const TYPES = { abonnement: 'Abonnements', virement: 'Virements vers tes comptes', revenu: 'Revenus réguliers' }
const COUL = { abonnement: 'var(--accent)', virement: '#7f9bfa', revenu: 'var(--up)' }
const shift = (m, n) => { const [y, k] = m.split('-').map(Number); const t = y * 12 + k - 1 + n; return `${Math.floor(t / 12)}-${String((t % 12) + 1).padStart(2, '0')}` }

export default function Abonnements() {
  const { status, bump } = useApp()
  const [mois, setMois] = useState(null)
  const [jour, setJour] = useState(null)
  const [err, setErr] = useState(null)
  const { data: d, error, reload } = useApi(`/api/abonnements${mois && !DEMO ? `?mois=${mois}` : ''}`)
  if (status && !status.donnees) return <><div className="topbar"><h1>Budget</h1></div><Empty /></>
  const go = (n) => { setMois(shift(d.mois, n)); setJour(null) }
  const ignorer = async (cle, oui) => {
    setErr(null)
    try { await api('/api/abonnements/ignorer', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cle, ignorer: oui }) }); reload(); bump() } catch (e) { setErr(e) }
  }
  const annuel = async (cle, oui) => {
    setErr(null)
    try { await api('/api/abonnements/annuel', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cle, annuel: oui }) }); reload(); bump() } catch (e) { setErr(e) }
  }
  const nommer = async (cle, nom) => {
    setErr(null)
    try { await api('/api/abonnements/nom', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cle, nom }) }); reload() } catch (e) { setErr(e) }
  }
  return (
    <>
      <div className="topbar"><h1>Budget</h1><BudgetTabs /></div>
      <ErrorBox error={error || err} />
      {d && <div className="stack">
        <section className="card">
          <div className="kpis">
            <div className="kpi"><div className="muted small">Tes abonnements</div><div className="v num">{fmtEur(d.par_mois, 2)}</div><div className="muted small">par mois</div></div>
            <div className="kpi"><div className="muted small">Sur une année</div><div className="v num">{fmtEur(d.par_an, 2)}</div><div className="muted small">au rythme actuel</div></div>
            <div className="kpi"><div className="muted small">Encore à prélever</div><div className="v num">{fmtEur(d.reste_a_prelever, 2)}</div><div className="muted small">en {fmtDate(d.mois + '-01', { month: 'long', year: 'numeric' })}</div></div>
          </div>
        </section>
        {d.banques_vides?.map((b) => <div key={b} className="alert">{b} est reliée mais n'a transmis aucun compte : ses abonnements manquent ici. <Link to="/banque">Voir comment la relier</Link></div>)}
        <Calendrier d={d} go={go} jour={jour} setJour={setJour} />
        {Object.entries(TYPES).map(([t, titre]) => {
          const rows = d.series.filter((s) => s.type === t)
          if (!rows.length) return t === 'abonnement' ? (
            <section key={t} className="card"><h2>{titre}</h2><p className="muted small" style={{ margin: 0 }}>Aucun trouvé pour l'instant. Il faut 3 paiements mensuels semblables, ou 2 paiements à un an d'écart.</p></section>) : null
          return (
            <section key={t} className="card">
              <h2>{titre}</h2>
              {rows.map((s) => (
                <div key={s.cle + s.sens + s.id_compte} className="sub-row">
                  <i style={{ background: t === 'abonnement' ? colorOf('budget', s.categorie) : COUL[t] }} />
                  <div className="sub-main"><Nom s={s} save={nommer} />
                    <div className="muted small">{s.retard ? 'Attendu, pas encore passé' : `Prochain le ${fmtDate(s.prochain)}`}, {s.nb > 1 ? `${s.nb} paiements depuis` : 'payé'} le {fmtDate(s.depuis)}{d.comptes?.length > 1 && `, ${s.compte}`}</div>
                    {s.declare && !DEMO && <button className="class-btn" onClick={() => annuel(s.cle, false)}>Pas annuel</button>}
                    {s.hausse && <div className="small" style={{ color: 'var(--warning)' }}>A augmenté de {fmtEur(s.hausse, 2)}</div>}</div>
                  <div className="sub-amount"><div className="num" style={{ fontWeight: 650 }}>{fmtEur(s.montant, 2)}</div><div className="muted small">{s.frequence === 'annuel' ? 'par an' : `${fmtEur(s.par_an)} par an`}</div>{s.frequence === 'annuel' && <div className="muted small">{fmtEur(s.par_mois, 2)} par mois</div>}</div>
                  {!DEMO && <button className="class-btn" onClick={() => ignorer(s.cle, true)} aria-label={`Retirer ${s.nom} de la liste`}>Retirer</button>}
                </div>))}
            </section>)
        })}
        {d.vus_une_fois?.length > 0 && (
          <section className="card"><h2>Payés une seule fois</h2>
            <p className="muted small" style={{ marginTop: 0 }}>Annuels ou arrêtés : un seul paiement ne suffit pas pour le savoir. Ils ne comptent pas dans le total.</p>
            {d.vus_une_fois.map((s) => (
              <div key={s.cle} className="sub-row">
                <i style={{ background: 'var(--text-2)' }} />
                <div className="sub-main"><b>{s.nom}</b>
                  <div className="muted small">Payé le {fmtDate(s.date)}, {s.compte}. Si c'est annuel : prochain vers le {fmtDate(s.si_annuel)}</div>
                  {!DEMO && <button className="class-btn" onClick={() => annuel(s.cle, true)} aria-label={`Compter ${s.nom} comme abonnement annuel`}>C'est annuel</button>}</div>
                <div className="sub-amount"><div className="num" style={{ fontWeight: 650 }}>{fmtEur(s.montant, 2)}</div></div>
                {!DEMO && <button className="class-btn" onClick={() => ignorer(s.cle, true)} aria-label={`Retirer ${s.nom} de la liste`}>Retirer</button>}
              </div>))}
          </section>)}
        {d.ignores?.length > 0 && !DEMO && (
          <section className="card"><h2>Retirés de la liste</h2>
            <div className="row">{d.ignores.map((k) => <button key={k} className="chip" onClick={() => ignorer(k, false)}>Remettre {k}</button>)}</div>
          </section>)}
        {d.comptes?.length > 0 && <section className="card"><h2>Comptes regardés</h2>
          {d.comptes.map((c) => <div key={c.id} className="row small" style={{ justifyContent: 'space-between', padding: '4px 0' }}>
            <b>{c.nom}</b><span className="muted">{c.operations ? `${c.operations} opération${c.operations > 1 ? 's' : ''} depuis le ${fmtDate(c.depuis)}` : 'aucune opération reçue'}</span></div>)}
        </section>}
        <p className="muted small">Repérés dans tes comptes reliés : même libellé, montant proche, tous les mois ou tous les ans. Les dates à venir sont estimées. <Link to="/banque">Relier un autre compte</Link></p>
      </div>}
    </>
  )
}

function Nom({ s, save }) {
  const [edit, setEdit] = useState(false)
  const [v, setV] = useState(s.nom)
  if (!edit) return <div className="row" style={{ gap: 4 }}><b>{s.nom}</b>{!DEMO && <button className="class-btn" onClick={() => { setV(s.nom); setEdit(true) }} aria-label={`Renommer ${s.nom}`}>Renommer</button>}</div>
  return (
    <form className="row" onSubmit={(e) => { e.preventDefault(); setEdit(false); save(s.cle, v) }}>
      <input className="input" style={{ width: 200 }} aria-label="Nouveau nom" value={v} autoFocus maxLength={44} onChange={(e) => setV(e.target.value)} />
      <button className="btn primary">Enregistrer</button><button type="button" className="class-btn" onClick={() => setEdit(false)}>Annuler</button>
    </form>)
}

function Calendrier({ d, go, jour, setJour }) {
  const [y, m] = d.mois.split('-').map(Number)
  const n = new Date(y, m, 0).getDate()
  const decal = (new Date(y, m - 1, 1).getDay() + 6) % 7
  const parJour = {}
  d.evenements.forEach((e) => { (parJour[Number(e.date.slice(8))] ||= []).push(e) })
  const auj = d.aujourdhui.startsWith(d.mois) ? Number(d.aujourdhui.slice(8)) : null
  const liste = jour ? parJour[jour] || [] : d.evenements.filter((e) => e.prevu)
  return (
    <section className="card">
      <div className="card-title"><h2>{fmtDate(d.mois + '-01', { month: 'long', year: 'numeric' })}</h2>
        {!DEMO && <div className="row"><button className="btn" onClick={() => go(-1)} aria-label="Mois précédent">‹</button><button className="btn" onClick={() => go(1)} aria-label="Mois suivant">›</button></div>}</div>
      <div className="cal">
        {JOURS.map((j) => <div key={j} className="cal-h">{j}</div>)}
        {Array.from({ length: decal }, (_, i) => <div key={'v' + i} />)}
        {Array.from({ length: n }, (_, i) => i + 1).map((j) => {
          const ev = parJour[j] || []
          const cls = 'cal-d' + (j === auj ? ' today' : '') + (j === jour ? ' on' : '')
          if (!ev.length) return <div key={j} className={cls}><span>{j}</span></div>
          return (
            <button key={j} className={cls + ' has'} aria-pressed={j === jour} onClick={() => setJour(j === jour ? null : j)}
              aria-label={`${j} : ${ev.map((e) => `${e.nom} ${fmtEur(e.montant, 2)}`).join(', ')}`}>
              <span>{j}</span>
              {ev.slice(0, 2).map((e, k) => <span key={k} className={'cal-e' + (e.prevu ? ' prevu' : '')} style={{ '--c': COUL[e.type] }}><b>{e.nom}</b><em>{fmtEur(e.montant)}</em></span>)}
              {ev.length > 2 && <span className="muted cal-plus">+{ev.length - 2}</span>}
            </button>)
        })}
      </div>
      <div className="row small muted" style={{ margin: '12px 0' }}>
        {Object.entries(TYPES).map(([t, l]) => <span key={t} className="level"><i style={{ background: COUL[t] }} />{l}</span>)}<span>Contour pointillé : à venir</span></div>
      <h3 style={{ margin: '4px 0' }}>{jour ? `Le ${fmtDate(`${d.mois}-${String(jour).padStart(2, '0')}`)}` : 'À venir ce mois-ci'}</h3>
      {liste.length ? liste.map((e, i) => (
        <div key={i} className="spread" style={{ padding: '8px 0', borderBottom: '1px solid var(--border)' }}>
          <span><strong>{e.nom}</strong> <span className="muted small">{fmtDate(e.date, { day: '2-digit', month: '2-digit' })}{e.prevu ? ', estimé' : ''}</span></span>
          <span className="num" style={{ fontWeight: 600, color: e.sens === 'entree' ? 'var(--up)' : undefined }}>{e.sens === 'entree' ? '+' : '−'}{fmtEur(e.montant, 2)}</span>
        </div>)) : <p className="muted small" style={{ margin: 0 }}>Rien de prévu.</p>}
    </section>
  )
}
