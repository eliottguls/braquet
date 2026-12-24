import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useApi, useApp, fmtEur, fmtDate, fmtPct } from '../lib.js'
import { Choix, Empty, ErrorBox, Montant, Skeleton } from '../components/ui.jsx'
import { BudgetTabs } from './Budget.jsx'

const CLE = 'braquet-economies'
const lire = () => { try { return JSON.parse(localStorage.getItem(CLE)) || {} } catch { return {} } }
const mois = (m) => fmtDate(m + '-01', { month: 'long', year: 'numeric' })
const parAn = (v) => (v > 0 ? `−${fmtEur(v)} par an` : 'Rien de changé')

function Piste({ p, choix, onChoix }) {
  const [ouvert, setOuvert] = useState(false)
  const gain = p.options.find((o) => o.choix === choix)?.gain ?? 0
  return (
    <section className="card eco">
      <div className="eco-haut"><h2>{p.nom}</h2><span className={'eco-gain' + (gain ? '' : ' zero')}>{parAn(gain)}</span></div>
      <p>{fmtEur(p.par_mois)} par mois en moyenne <span className="muted">({p.nb} {p.unite}, {fmtEur(p.panier)} à chaque fois)</span></p>
      {p.hausse && <p className="muted">En hausse : {fmtEur(p.avant)} par mois en début de période, {fmtEur(p.recent)} récemment.</p>}
      <small className="muted eco-choix">J'en dépense moins :</small>
      <Choix label={`${p.nom}, combien en moins`} options={p.options.map((o) => [o.choix, o.nom])} value={choix} onChange={onChoix} />
      <p className="muted">{p.idee}</p>
      <button className="class-btn" aria-expanded={ouvert} onClick={() => setOuvert(!ouvert)}>{ouvert ? 'Masquer le détail' : 'Voir où part cet argent'}</button>
      {ouvert && <ul className="eco-lieux">
        {p.marchands.map((m) => <li key={m.nom}><span>{m.nom} <span className="muted">{m.nb} fois</span></span><span className="num">{fmtEur(m.total)}</span></li>)}
        {p.autres > 0 && <li className="muted"><span>et {p.autres} autre{p.autres > 1 ? 's' : ''}</span></li>}
      </ul>}
    </section>)
}

export default function Economies() {
  const { status } = useApp()
  const { data: e, error } = useApi('/api/economies')
  const [choix, setChoix] = useState(lire) // gardé sur cet appareil ; ne change rien aux données
  const regler = (id, v) => setChoix((c) => {
    const n = { ...c, [id]: v }
    try { localStorage.setItem(CLE, JSON.stringify(n)) } catch { /* navigation privée */ }
    return n
  })
  const top = <div className="topbar"><h1>Budget</h1><BudgetTabs /></div>
  if (status && !status.donnees) return <>{top}<Empty /></>
  if (!e) return <>{top}{error ? <ErrorBox error={error} /> : <Skeleton hero />}</>
  if (e.vide) return (
    <>{top}
      <div className="card empty"><h2>Pas encore assez de recul</h2>
        <p className="muted">Il faut au moins trois mois complets de dépenses pour trouver des pistes fiables.</p>
        <Link to="/banque" className="btn primary">Relier ma banque</Link></div>
    </>)
  const de = (p) => (p.options.some((o) => o.choix === choix[p.id]) ? choix[p.id] : p.depart)
  const stop = (a) => choix['abo:' + a.id] ?? a.depart
  const total = e.pistes.reduce((s, p) => s + p.options.find((o) => o.choix === de(p)).gain, 0)
    + e.abonnements.reduce((s, a) => s + (stop(a) ? a.par_an : 0), 0)
  const arretes = e.abonnements.reduce((s, a) => s + (stop(a) ? a.par_an : 0), 0)
  const s = e.especes, n = e.non_reconnu
  return (
    <>{top}
      <div className="stack">
        <div className="hero-block">
          <div className="hero-label">Avec les choix ci-dessous, tu économiserais</div>
          <Montant id="economies" className="hero" as="div" value={total} />
          <p style={{ margin: '6px 0 0' }}>par an, soit {fmtEur(total / 12)} par mois.</p>
          <p className="muted" style={{ margin: '4px 0 12px' }}>Calculé sur tes dépenses de {mois(e.du)} à {mois(e.au)}, sans les vacances, tes projets ni les gros achats. Change un choix, le total suit.</p>
        </div>
        <div className="grid2 eco-grille">
          {e.pistes.map((p) => <Piste key={p.id} p={p} choix={de(p)} onChoix={(v) => regler(p.id, v)} />)}
          {e.abonnements.length > 0 && <section className="card eco">
            <div className="eco-haut"><h2>Abonnements</h2><span className={'eco-gain' + (arretes ? '' : ' zero')}>{parAn(arretes)}</span></div>
            <p className="muted" style={{ marginBottom: 12 }}>Active ceux dont tu pourrais te passer.</p>
            {e.abonnements.map((a) => (
              <button key={a.id} className="abo-stop" role="switch" aria-checked={stop(a)} aria-label={`Arrêter ${a.nom}`} onClick={() => regler('abo:' + a.id, !stop(a))}>
                <span className="grow">{a.nom}{a.frais && <small className="muted">Frais : certaines banques n'en prennent pas.</small>}</span>
                <span className="num">{fmtEur(a.par_an)} par an</span><i aria-hidden="true" />
              </button>))}
          </section>}
        </div>
        {s && <section className="card eco">
          <div className="eco-haut"><h2>Argent qui dort</h2>{s.gain > 0 && <span className="eco-gain">+{fmtEur(s.gain)} par an</span>}</div>
          <p>Tu as {fmtEur(s.solde)} sur tes comptes courants. {s.libre > 0 ? <>Il reste {fmtEur(s.libre)} de place sur ton livret A : ils rapporteraient environ {fmtEur(s.gain)} par an.</> : 'Ton livret A est plein.'}</p>
          {s.dort >= 500 && <p>Pour les {fmtEur(s.dort)} suivants, regarde les <Link to="/propositions">scénarios de placement</Link>.</p>}
          <p className="muted">Compté en gardant deux mois de dépenses sur le compte, et à part du total. Livret A : {fmtPct(s.taux, false)} depuis le <a href={s.source} target="_blank" rel="noreferrer">{fmtDate(s.depuis)}</a>, {fmtEur(s.plafond)} de versements au plus.</p>
        </section>}
        {n.nb > 0 && <section className="card eco">
          <h2 style={{ margin: 0 }}>Ce que l'analyse ne voit pas</h2>
          <p>{n.nb} dépenses ne sont pas reconnues, pour {fmtEur(n.total)} ({n.part} % du total). Elles ne sont dans aucune piste.</p>
          <p><Link to="/budget?cat=%C3%80%20cat%C3%A9goriser">Classer ces dépenses</Link></p>
        </section>}
      </div>
    </>)
}
