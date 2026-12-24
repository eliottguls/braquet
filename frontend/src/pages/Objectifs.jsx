import { useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { api, useApi, useApp, fmtEur, fmtPct, fmtDate, untilLabel, colorOf, DEMO } from '../lib.js'
import { Empty, ErrorBox, Repli, Skeleton, Status, Ticks } from '../components/ui.jsx'
import { GoalChart } from '../components/charts.jsx'
import Regles from './Regles.jsx'

const nombre = (v) => Number(String(v).replace(/\s/g, '').replace(',', '.')) || 0
const pct = (v) => `${Math.round(v)} %`
const chance = (v) => (v >= 99.5 ? 'plus de 99 %' : v < 0.5 ? 'moins de 1 %' : `${Math.round(v)} %`)
export const duree = (n) => { const y = Math.floor(n / 12), m = n % 12; return [y && `${y} an${y > 1 ? 's' : ''}`, m && `${m} mois`].filter(Boolean).join(' et ') || 'ce mois-ci' }
const quand = (d, n) => new Date(d.annee, d.mois_actuel - 1 + n, 1).toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' })
const couleur = (p) => colorOf('poche', `projet-${p.id}`, p)

export function ProjetsTabs() {
  return <nav className="chips" aria-label="Projets">{[['/objectifs', 'Mes projets'], ['/propositions', 'Scénarios'], ['/avenir', 'Avenir']].map(([to, l]) => <NavLink key={to} to={to} className={({ isActive }) => 'chip' + (isActive ? ' on' : '')}>{l}</NavLink>)}</nav>
}

export default function Objectifs() {
  const { status, bump } = useApp()
  const plan = useApi('/api/poches'), strat = useApi('/api/strategie'), buts = useApi('/api/goals')
  const [form, setForm] = useState(null) // null, { nom } ou une poche
  const [ouvert, setOuvert] = useState(null)
  const top = <div className="topbar"><h1>Projets</h1><ProjetsTabs /></div>
  if (status && !status.donnees) return <>{top}<Empty /></>
  const error = plan.error || strat.error || buts.error, d = plan.data, s = strat.data, g = buts.data
  if (!d || !s || !g) return <>{top}{error ? <ErrorBox error={error} /> : <Skeleton hero />}</>
  const fini = () => { setForm(null); plan.reload(); strat.reload(); buts.reload(); bump() }
  const formulaire = (p) => <Formulaire key={p?.id || 'nouveau'} p={p?.id ? p : null} nom={p?.nom} comptes={g.comptes} done={fini} cancel={() => setForm(null)} />
  const classeur = g.objectifs.filter((x) => !x.app)
  // du plus proche au plus lointain ; les poches sans date et celles en pause ferment la marche
  const rang = (p) => (p.pause ? 2000 : p.regle ? p.mois : 1000)
  const route = [...d.poches].sort((a, b) => rang(a) - rang(b))
  const revoir = s.controles.filter((c) => !c.ok && c.nom !== 'Versements')
  return (
    <>
      {top}
      {route.length === 0 ? (form ? formulaire(form) : (
        <div className="card empty"><h2>Quel est ton prochain projet ?</h2>
          <p className="muted">Donne un montant et une date. Braquet te dit combien mettre de côté chaque mois, et si tu y arriveras.</p>
          {!DEMO && <div className="row" style={{ justifyContent: 'center' }}>{['Voiture', 'Maison', 'Retraite', 'Voyage', 'Autre'].map((n) => <button key={n} className="btn" onClick={() => setForm({ nom: n === 'Autre' ? '' : n })}>{n}</button>)}</div>}</div>)) : (
        <div className="home">
          <div className="home-main">
            <Verdict d={d} />
            <section style={{ marginTop: 32 }}>
              <div className="card-title keep"><h2 className="titre">Ta route</h2>{!DEMO && !form && <button className="btn" onClick={() => setForm({ nom: '' })}>Ajouter un projet</button>}</div>
              {form && !form.id && formulaire(form)}
              <ol className="route">{route.map((p) => <li key={p.id}>{form?.id === p.id ? formulaire(form)
                : <Etape d={d} p={p} s={s.poches.find((x) => x.id === p.id)} g={g.objectifs.find((x) => x.app?.id === p.id)} ouvert={ouvert === p.id} basculer={() => setOuvert(ouvert === p.id ? null : p.id)} edit={DEMO ? null : setForm} />}</li>)}</ol>
            </section>
          </div>
          <aside className="home-side">
            <Partage d={d} />
            <Virement s={s} />
            {revoir.length > 0 && <section className="card"><h2>À revoir</h2>{revoir.map((c) => <div key={c.nom} className="controle"><span className="verdict non" aria-hidden="true">!</span><span><b>{c.nom}</b><small>{c.texte}</small></span></div>)}</section>}
            <Link to="/bilan" className="card tap"><b>Bilan du mois</b><small className="muted" style={{ display: 'block' }}>Ce qui a changé sur tes comptes, à lire ou à imprimer</small></Link>
          </aside>
        </div>)}
      {classeur.length > 0 && <section style={{ marginTop: 36 }}><h2 className="titre" style={{ marginBottom: 12 }}>Suivis dans ton classeur</h2><div className="stack">{classeur.map((x) => <Projet key={x.poche} g={x} />)}</div></section>}
      {route.length > 0 && <div className="stack" style={{ marginTop: 28 }}>
        {!DEMO && <Repli titre="Mes règles" texte="Réserve de sécurité, répartition de tes lignes, tolérance, notes"><Regles s={s} done={fini} /></Repli>}
        <Repli titre="Comment c'est calculé" texte="Les hypothèses, et leurs limites">
          <p style={{ marginTop: 0 }}>Tes projets se partagent ce que tu peux mettre de côté chaque mois, dans l'ordre choisi dans les réglages. Un projet en retard récupère l'argent que les autres n'utilisent plus.</p>
          <p>Les chances viennent de 2 000 simulations. La Bourse y rapporte {fmtPct(s.hypotheses.rendement, false)} par an en moyenne, avec de fortes hausses et baisses. L'argent à l'abri rapporte {fmtPct(s.regles.taux_sur, false)} par an. Frais et impôts ne sont pas comptés.</p>
          <p style={{ marginBottom: 0 }}>Braquet applique tes choix et montre leurs conséquences possibles. Ce n'est pas un conseil de placement.</p></Repli></div>}
    </>
  )
}

function Verdict({ d }) {
  const manque = d.ecart < -0.5, f = d.phases[0]
  return (
    <section aria-label="Où en sont tes projets">
      <div className="muted">Projets prêts à temps</div>
      <div className="big num">{d.tenus} sur {d.actives}</div>
      <div className="change">{manque ? <>Il manque <b className="num">{fmtEur(-d.ecart)} par mois</b>{f && ` jusqu'en ${quand(d, f.a)}`}.</> : d.ecart < 1 ? 'Tout ce que tu peux mettre de côté est réparti.' : <>Il te reste <b className="num">{fmtEur(d.ecart)} par mois</b> après tes versements.</>}</div>
      {!DEMO && <div className="row" style={{ marginTop: 14 }}><Link to="/jauges" className="btn primary">Régler montants et dates</Link></div>}
    </section>)
}

// Ce que chaque projet demande ce mois-ci, face à ce qui est possible
function Partage({ d }) {
  const parts = d.phases[0]?.parts || [], nom = Object.fromEntries(d.poches.map((p) => [p.id, p])), reste = Math.max(0, d.ecart), cap = Math.max(0, d.capacite)
  return (
    <section className="card eco"><h2>Ton mois</h2>
      <p>Tu peux mettre <b className="num">{fmtEur(cap)}</b> de côté. Tes projets demandent <b className="num">{fmtEur(d.demande)}</b>.</p>
      {parts.length > 0 && <div className="split mois" role="img" aria-label={`${fmtEur(d.demande)} demandés pour ${fmtEur(cap)} possibles`}>
        {parts.map((q) => <i key={q.id} style={{ flex: q.montant, background: couleur(nom[q.id]) }} />)}{reste >= 1 && <i className="libre" style={{ flex: reste }} />}
        {d.ecart < -0.5 && <em style={{ left: `${cap / d.demande * 100}%` }} />}</div>}
      {d.ecart < -0.5 && <small className="muted">Le trait marque ce que tu peux verser. Ce qui dépasse prendra du retard.</small>}
      <dl className="facts" style={{ marginTop: 8 }}>{parts.map((q) => <div key={q.id}><dt><span className="cle" style={{ background: couleur(nom[q.id]) }} />{nom[q.id].nom}</dt><dd className="num">{fmtEur(q.montant)}</dd></div>)}
        {reste >= 1 && <div><dt><span className="cle libre" />Libre</dt><dd className="num">{fmtEur(reste)}</dd></div>}</dl>
    </section>)
}

function Virement({ s }) {
  const m = s.mois
  if (!s.poches.some((p) => p.part_visee != null)) return (
    <Link to="/propositions" className="card tap"><b>Où placer cet argent ?</b><small className="muted" style={{ display: 'block' }}>Compare trois scénarios, puis reprends celui que tu veux dans tes projets.</small></Link>)
  if (m.total <= 0) return null
  return (
    <section className="card eco"><h2>Où le mettre</h2>
      <dl className="facts">
        <div><dt><span className="cle" style={{ background: 'var(--accent)' }} />En Bourse{m.habituel_bourse != null && <small>Aujourd'hui, {fmtEur(m.habituel_bourse)} par mois en moyenne</small>}</dt><dd className="num">{fmtEur(m.bourse)}</dd></div>
        {s.lignes.filter((l) => l.achat > 0).map((l) => <div key={l.isin} className="sous"><dt>{l.nom}<small>{l.parts > 0 ? `${l.parts} part${l.parts > 1 ? 's' : ''} à ${fmtEur(l.cours, 2)}` : `moins d'une part (${fmtEur(l.cours, 2)})`}</small></dt><dd className="num">{fmtEur(l.achat)}</dd></div>)}
        <div><dt><span className="cle" style={{ background: 'var(--sur)' }} />À l'abri<small>Livrets, fonds euros</small></dt><dd className="num">{fmtEur(m.sur)}</dd></div>
      </dl>
      {m.une_fois >= 50 && <p>À placer une seule fois : <b className="num">{fmtEur(m.une_fois)}</b> en Bourse, pris sur l'argent déjà réservé.</p>}
    </section>)
}

function Anneau({ p }) {
  const v = Math.min(100, p.cible ? p.debut / p.cible * 100 : 0), c = 2 * Math.PI * 20
  return <svg className="anneau" viewBox="0 0 48 48" role="img" aria-label={`${pct(v)} de côté`}><circle cx="24" cy="24" r="20" /><circle cx="24" cy="24" r="20" className="fait" style={{ stroke: couleur(p), strokeDasharray: `${v / 100 * c} ${c}` }} /><text x="24" y="28.5" textAnchor="middle">{Math.round(v)}%</text></svg>
}

function etat(p) {
  const b = p.bilan
  if (p.pause) return ['', 'En pause']
  if (!p.regle) return ['option', 'À compléter']
  if (p.debut >= p.cible - 0.5 && !p.ferme) return ['oui', 'Prêt']
  if (b.tenu) return ['oui', 'À temps']
  return ['retard', p.ferme ? `Manque ${fmtEur(b.manque)}` : b.atteint ? `${duree(b.atteint - p.mois).replace(/ et .*/, '')} de retard` : 'Hors de portée']
}

function Etape({ d, p, s, g, ouvert, basculer, edit }) {
  const [cl, mot] = etat(p), b = p.bilan, r = s?.resultat
  return (
    <div className={'etape' + (p.pause ? ' pause' : '')}>
      <button type="button" className="etape-tete" aria-expanded={ouvert} onClick={basculer}>
        <Anneau p={p} />
        <span className="grow"><b>{p.nom}</b><small>{p.regle ? `${quand(d, p.mois)}${p.tous_les ? `, puis tous les ${duree(p.tous_les)}` : ''}` : 'Il manque un montant ou une date'}</small>
          <span className={'statut ' + cl}>{mot}</span></span>
        <span className="etape-fin num">{p.regle && <b>{fmtEur(p.cible)}</b>}{!p.pause && p.versement >= 1 && <small>{fmtEur(p.versement)} par mois</small>}</span>
      </button>
      {ouvert && <div className="etape-detail">
        {b && p.regle && !b.tenu && !p.ferme && b.atteint && <p>À ce rythme, ce sera prêt en <b>{quand(d, b.atteint)}</b>.</p>}
        {b && p.regle && p.ferme && <p>Tu aurais environ <b className="num">{fmtEur(Math.round(b.obtenu / 100) * 100)}</b> à cette date, soit {fmtEur(Math.round(b.obtenu_reel / 100) * 100)} au niveau des prix actuels.</p>}
        <dl className="facts">
          <div><dt>Déjà de côté</dt><dd className="num">{fmtEur(p.debut)}</dd></div>
          {p.regle && !p.ferme && p.cible > p.debut && <div><dt>Il manque</dt><dd className="num">{fmtEur(p.cible - p.debut)}</dd></div>}
          {p.tous_les && <div><dt>Après chaque achat<small>La poche repart de zéro</small></dt><dd className="num">{fmtEur(p.suite)} par mois</dd></div>}
          <div><dt>En Bourse{s?.app.securiser > 0 && s.part_visee > 0 && <small>Baisse jusqu'à zéro à l'approche de la date</small>}</dt><dd>{s?.part_visee != null ? `${pct(s.part_visee)} voulus` : 'Pas encore choisi'}{s?.part != null && <small className="muted" style={{ display: 'block', fontWeight: 400 }}>{pct(s.part)} aujourd'hui</small>}</dd></div>
          {r?.chance != null && <div><dt>Chances d'y arriver<small>Selon 2 000 simulations</small></dt><dd>{chance(r.chance)}</dd></div>}
        </dl>
        {r && r.p10 !== r.p90 && <p className="muted">Entre {fmtEur(r.p10)} et {fmtEur(r.p90)} dans 8 cas sur 10, pour {fmtEur(r.verse)} versés.{r.chance != null && r.chance < 80 && ` Pour y arriver 8 fois sur 10 : ${fmtEur(Math.ceil(r.besoin))} par mois.`}</p>}
        {r && s.choix.length > 0 && <Comparer p={s} />}
        {g?.projection?.length > 0 && p.regle && <GoalChart history={g.historique} projection={g.projection} target={g.cible} />}
        {edit && s && <div className="row"><button className="btn" onClick={() => edit(s.app)}>Modifier</button><Link to="/jauges" className="btn">Régler</Link></div>}
      </div>}
    </div>)
}

function Comparer({ p }) {
  const [open, setOpen] = useState(false)
  return <>
    <button className="class-btn" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Masquer la comparaison' : 'Comparer avec plus ou moins de Bourse'}</button>
    {open && <div className="table-wrap" style={{ marginBottom: 8 }}><table className="data serre">
      <thead><tr><th>En Bourse</th>{p.cible != null && <th className="r">Atteint</th>}<th className="r">Mauvais cas</th><th className="r large">Au milieu</th><th className="r">Perte</th></tr></thead>
      <tbody>{p.choix.map((c) => <tr key={c.bourse}><td className="num">{pct(c.bourse)}{c.bourse === p.app.bourse && <b> (toi)</b>}</td>{p.cible != null && <td className="r num">{chance(c.chance)}</td>}<td className="r num">{fmtEur(c.p10)}</td><td className="r num large">{fmtEur(c.p50)}</td><td className="r num">{pct(c.perte)}</td></tr>)}</tbody></table>
      <p className="muted small">Mauvais cas : 1 fois sur 10, tu as encore moins. Perte : le risque de finir sous les {fmtEur(p.resultat.verse)} mis de ta poche.</p></div>}
  </>
}

function phrase(g) {
  if (g.cible == null) return "Ajoute un montant visé pour suivre l'avancée."
  if (g.statut === 'Atteint') return 'Objectif atteint, bravo.'
  const reste = `Il manque ${fmtEur(g.cible - g.actuel)}.`
  if (g.date_cible && g.versement_necessaire != null) {
    if (g.statut === 'En retard') return `${reste} Il faudrait mettre ${fmtEur(Math.ceil(g.versement_necessaire))} par mois${g.versement_prevu > 0 ? `, tu prévois ${fmtEur(g.versement_prevu)}` : ''}.`
    return `${reste} Avec ${fmtEur(g.versement_prevu)} par mois, tu y seras à temps.`
  }
  if (g.date_estimee) return `${reste} À ce rythme, tu y seras en ${fmtDate(g.date_estimee, { month: 'long', year: 'numeric' })}.`
  return `${reste} Ajoute un montant par mois pour estimer la date.`
}

function Projet({ g }) {
  const [open, setOpen] = useState(false)
  return (
    <section className="card">
      <div className="spread"><span className="grow"><b className="projet-nom"><i style={{ background: colorOf('poche', g.poche, g.app) }} />{g.nom}</b><small>{g.date_cible ? `${fmtDate(g.date_cible)}, ${untilLabel(g.date_cible).toLowerCase()}` : 'Sans date'}</small></span><Status statut={g.statut} /></div>
      <Ticks pct={g.progression} />
      <div className="spread"><b className="num">{fmtEur(g.actuel)}</b><span className="muted num">{g.cible != null ? `sur ${fmtEur(g.cible)}, ${Math.round(g.progression)} %` : ''}</span></div>
      <p style={{ margin: '10px 0 4px' }}>{phrase(g)}</p>
      {g.mois_couverts != null && <p className="muted small" style={{ margin: 0 }}>{g.mois_couverts.toLocaleString('fr-FR')} mois de dépenses couverts{g.mois_vises ? ` sur ${g.mois_vises} visés` : ''}.</p>}
      <div className="row"><button className="class-btn" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Masquer le détail' : 'Voir le détail'}</button></div>
      {open && <div style={{ marginTop: 10 }}>
        <GoalChart history={g.historique} projection={g.projection} target={g.cible} />
        {g.statut === 'En retard' && <><h3 className="small muted">Pour y arriver, au choix</h3><ul className="choix">
          {g.versement_necessaire != null && <li>mettre {fmtEur(Math.ceil(g.versement_necessaire))} par mois</li>}
          {g.date_estimee && <li>viser {fmtDate(g.date_estimee, { month: 'long', year: 'numeric' })}</li>}
          {g.cible_atteignable > 0 && <li>réduire le montant à {fmtEur(g.cible_atteignable)}</li>}</ul></>}
        <p className="muted small">{g.comptes.length ? `Suivi avec ${g.comptes.map((c) => c.nom).join(', ')}.` : g.app ? 'Suivi avec le montant que tu as réservé : pense à le mettre à jour.' : ''} {g.rendement_vise > 0 ? `Calcul avec ${fmtPct(g.rendement_vise, false)} de rendement par an, qui n'est pas garanti.` : 'Calcul sans aucun rendement.'}</p>
        {g.regle_de_gestion && <p className="small">{g.regle_de_gestion}</p>}
      </div>}
    </section>
  )
}

export function Formulaire({ p, comptes, done, cancel, nom = '' }) {
  const [v, setV] = useState({ nom: p?.nom || nom, cible: p?.cible ?? '', date: p?.date || '', versement: p?.versement || '', reserve: p?.reserve || '', suivi: p?.comptes?.length ? 'comptes' : 'reserve', comptes: p?.comptes || [], placements: p?.placements || '', ailleurs: p?.ailleurs || '', bourse: p?.bourse ?? '', securiser: p?.securiser || '' })
  const [err, setErr] = useState(null)
  const [suppr, setSuppr] = useState(false)
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value })
  const save = async (e) => {
    e.preventDefault(); setErr(null)
    const body = { id: p?.id, nom: v.nom, cible: nombre(v.cible) || null, date: v.date || null, versement: nombre(v.versement), ailleurs: nombre(v.ailleurs), reserve: v.suivi === 'reserve' ? nombre(v.reserve) : 0, comptes: v.suivi === 'comptes' ? v.comptes : [],
      placements: v.suivi === 'reserve' ? nombre(v.placements) : 0, bourse: String(v.bourse).trim() === '' ? null : nombre(v.bourse), securiser: nombre(v.securiser) }
    try { await api('/api/projets', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); done() } catch (x) { setErr(x) }
  }
  const retirer = async () => { try { await api(`/api/projets/${p.id}`, { method: 'DELETE' }); done() } catch (x) { setErr(x) } }
  const demain = new Date(Date.now() + 864e5).toLocaleDateString('sv')
  return (
    <form className="card projet-form" onSubmit={save}>
      <h2>{p ? 'Modifier le projet' : 'Nouveau projet'}</h2>
      <div className="champs">
        <label>Nom<input className="input" required maxLength={60} value={v.nom} onChange={set('nom')} /></label>
        <label>Montant visé, en euros (facultatif)<input className="input num" inputMode="decimal" value={v.cible} onChange={set('cible')} /></label>
        <label>Pour quand (facultatif)<input className="input" type="date" min={demain} value={v.date} onChange={set('date')} /></label>
        <label>Mis de côté par mois, en euros<input className="input num" inputMode="decimal" value={v.versement} onChange={set('versement')} /></label>
      </div>
      <fieldset><legend>Ce que tu as déjà</legend>
        <label className="radio"><input type="radio" name="suivi" checked={v.suivi === 'reserve'} onChange={() => setV({ ...v, suivi: 'reserve' })} />Une partie de mon argent</label>
        {v.suivi === 'reserve' && <div className="champs">
          <label>Sur tes comptes et livrets, en euros<input className="input num" inputMode="decimal" placeholder="0" value={v.reserve} onChange={set('reserve')} /></label>
          <label>Part de tes placements, en %<input className="input num" inputMode="decimal" placeholder="0" value={v.placements} onChange={set('placements')} /></label></div>}
        <label className="radio"><input type="radio" name="suivi" checked={v.suivi === 'comptes'} onChange={() => setV({ ...v, suivi: 'comptes' })} />Tout l'argent d'un compte</label>
        {v.suivi === 'comptes' && comptes.map((c) => <label key={c.id} className="radio sous"><input type="checkbox" checked={v.comptes.includes(c.id)} onChange={(e) => setV({ ...v, comptes: e.target.checked ? [...v.comptes, c.id] : v.comptes.filter((x) => x !== c.id) })} />{c.nom} ({fmtEur(c.valeur)})</label>)}
        <div className="champs"><label>Gardé ailleurs, hors de Braquet, en euros (PEE, PER…)<input className="input num" inputMode="decimal" placeholder="0" value={v.ailleurs} onChange={set('ailleurs')} /></label></div>
      </fieldset>
      <fieldset><legend>Ta stratégie (facultatif)</legend>
        <div className="champs">
          <label>Part en Bourse voulue, en %<input className="input num" inputMode="decimal" placeholder="Pas encore choisi" value={v.bourse} onChange={set('bourse')} /></label>
          <label>Sortir de la Bourse sur les dernières années<select className="select" value={v.securiser || 0} onChange={set('securiser')}>{[0, 1, 2, 3, 5, 8, 10].map((n) => <option key={n} value={n}>{n === 0 ? 'Non' : n === 1 ? 'La dernière année' : `Les ${n} dernières années`}</option>)}</select></label>
        </div></fieldset>
      <ErrorBox error={err} />
      <div className="row"><button className="btn primary" disabled={v.suivi === 'comptes' && !v.comptes.length}>{p ? 'Enregistrer' : 'Créer le projet'}</button><button type="button" className="btn" onClick={cancel}>Annuler</button>
        {p && (suppr ? <button type="button" className="btn danger" onClick={retirer}>Oui, supprimer « {p.nom} »</button> : <button type="button" className="class-btn" onClick={() => setSuppr(true)}>Supprimer</button>)}</div>
    </form>
  )
}

