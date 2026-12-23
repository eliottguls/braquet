import { useEffect, useState } from 'react'
import { Link, NavLink } from 'react-router-dom'
import { api, useApi, useApp, fmtEur, fmtPct, fmtDate, untilLabel, colorOf, DEMO, SLIDERS } from '../lib.js'
import { Empty, ErrorBox, Repli, Skeleton, Status, Ticks } from '../components/ui.jsx'
import { GoalChart, FanChart } from '../components/charts.jsx'

const nombre = (v) => Number(String(v).replace(/\s/g, '').replace(',', '.')) || 0

export function ProjetsTabs() {
  return <nav className="chips" aria-label="Projets">{[['/objectifs', 'Projets'], ['/strategie', 'Stratégie'], ...(DEMO ? [] : [['/jauges', 'Jauges']])].map(([to, l]) => <NavLink key={to} to={to} className={({ isActive }) => 'chip' + (isActive ? ' on' : '')}>{l}</NavLink>)}</nav>
}

export default function Objectifs() {
  const { status, bump } = useApp()
  const { data, error, reload } = useApi('/api/goals')
  const [form, setForm] = useState(null) // null, 'nouveau' ou un projet
  if (status && !status.donnees) return <><div className="topbar"><h1>Projets</h1></div><Empty /></>
  if (!data) return <><div className="topbar"><h1>Projets</h1></div>{error ? <ErrorBox error={error} /> : <Skeleton hero />}</>
  const goals = data.objectifs
  const fini = () => { setForm(null); reload(); bump() }
  const trop = data.reserve > data.disponible + 1
  const charge = data.epargne_habituelle != null && data.versements > data.epargne_habituelle + 1
  return (
    <>
      <div className="topbar"><h1>Projets</h1><ProjetsTabs /><Link to="/bilan" className="btn">Bilan du mois</Link></div>
      <Avenir />
      <section style={{ marginTop: 36 }}>
        <div className="card-title keep"><h2 className="titre">Tes projets</h2>{!DEMO && form !== 'nouveau' && goals.length > 0 && <button className="btn" onClick={() => setForm('nouveau')}>Ajouter un projet</button>}</div>
        {form === 'nouveau' && <Formulaire comptes={data.comptes} done={fini} cancel={() => setForm(null)} />}
        {goals.length === 0 && form !== 'nouveau' && (
          <div className="card empty"><h2>Aucun projet pour le moment</h2>
            <p className="muted">Une voiture, un voyage, une réserve en cas de coup dur : donne un montant et une date, Braquet te dit combien mettre de côté chaque mois.</p>
            {!DEMO && <button className="btn primary" onClick={() => setForm('nouveau')}>Créer mon premier projet</button>}</div>)}
        {trop && <div className="alert" style={{ marginBottom: 12 }}>Tu as réservé {fmtEur(data.reserve)} pour tes projets, mais tu n'as que {fmtEur(data.disponible)} sur tes comptes courants et livrets.</div>}
        {charge && <div className="alert" style={{ marginBottom: 12 }}>Tes projets demandent {fmtEur(data.versements)} par mois. En moyenne, tu mets de côté {fmtEur(data.epargne_habituelle)} par mois.</div>}
        <div className="stack">
          {goals.map((g) => form?.id && form.id === g.app?.id
            ? <Formulaire key={g.poche} p={g.app} comptes={data.comptes} done={fini} cancel={() => setForm(null)} />
            : <Projet key={g.poche} g={g} edit={g.app && !DEMO ? () => setForm(g.app) : null} />)}
        </div>
      </section>
    </>
  )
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

function Projet({ g, edit }) {
  const [open, setOpen] = useState(false)
  return (
    <section className="card">
      <div className="spread"><span className="grow"><b className="projet-nom"><i style={{ background: colorOf('poche', g.poche, g.app) }} />{g.nom}</b><small>{g.date_cible ? `${fmtDate(g.date_cible)}, ${untilLabel(g.date_cible).toLowerCase()}` : 'Sans date'}</small></span><Status statut={g.statut} /></div>
      <Ticks pct={g.progression} />
      <div className="spread"><b className="num">{fmtEur(g.actuel)}</b><span className="muted num">{g.cible != null ? `sur ${fmtEur(g.cible)}, ${Math.round(g.progression)} %` : ''}</span></div>
      <p style={{ margin: '10px 0 4px' }}>{phrase(g)}</p>
      {g.mois_couverts != null && <p className="muted small" style={{ margin: 0 }}>{g.mois_couverts.toLocaleString('fr-FR')} mois de dépenses couverts{g.mois_vises ? ` sur ${g.mois_vises} visés` : ''}.</p>}
      <div className="row"><button className="class-btn" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? 'Masquer le détail' : 'Voir le détail'}</button>{edit && <button className="class-btn" onClick={edit}>Modifier</button>}</div>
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

export function Range({ id, k, value, onChange, max: limite }) {
  const [min, max, step] = SLIDERS[k]
  const m = limite != null ? Math.min(max, limite) : max
  return <input id={id} type="range" min={min} max={m} step={step} value={Math.min(m, Math.max(min, value))} onChange={onChange} />
}

function Avenir() {
  const [ans, setAns] = useState(10)
  const [f, setF] = useState(null)
  const [query, setQuery] = useState('')
  const { data: s, error } = useApi('/api/projection' + query)
  useEffect(() => {
    if (!f) return
    const t = setTimeout(() => setQuery(`?epargne=${f.epargne}&place=${Math.min(f.place, f.epargne)}&rendement=${f.rendement}`), 300)
    return () => clearTimeout(t)
  }, [f])
  if (!s) return error ? <ErrorBox error={error} /> : <Skeleton hero />
  const v = f || { epargne: s.epargne, place: s.place, rendement: s.rendement }
  const set = (k) => (e) => setF({ ...v, [k]: Number(e.target.value) })
  const fin = s.serie[ans], h = s.habitudes
  return (
    <>
      <div className="home">
        <section className="home-main" aria-label="Ton patrimoine plus tard">
          <div className="muted">Dans {ans} ans, tu pourrais avoir environ</div>
          <div className="big num">{fmtEur(Math.round(fin.p50 / 100) * 100)}</div>
          <div className="change">entre {fmtEur(Math.round(fin.p10 / 100) * 100)} et {fmtEur(Math.round(fin.p90 / 100) * 100)} dans 8 cas sur 10</div>
          <dl className="origin">
            <div><dt>Tu as déjà</dt><dd className="num">{fmtEur(s.depart)}</dd></div>
            <div><dt>Tu ajouterais</dt><dd className="num">{fmtEur(fin.verse - s.depart)}</dd></div>
            <div><dt>{fin.p50 >= fin.verse ? 'Gain estimé' : "Perdu avec l'inflation"}</dt><dd className="num">{fmtEur(Math.abs(fin.p50 - fin.verse))}</dd></div>
          </dl>
          <FanChart data={s.serie.slice(0, ans + 1)} />
          <div className="chips" role="group" aria-label="Horizon" style={{ marginTop: 12 }}>{[5, 10, 20, 30].map((n) => <button key={n} className={'chip' + (ans === n ? ' on' : '')} aria-pressed={ans === n} onClick={() => setAns(n)}>{n} ans</button>)}</div>
        </section>
        <aside className="home-side">
          <section className="card">
            <h2>Et si tu changeais ?</h2>
            {!DEMO && <>
              <Curseur id="p-e" label="Mis de côté par mois" v={fmtEur(v.epargne)}><Range id="p-e" k="epargne" value={v.epargne} onChange={set('epargne')} /></Curseur>
              <Curseur id="p-p" label="Dont placé en Bourse" v={fmtEur(Math.min(v.place, v.epargne))}><Range id="p-p" k="place" value={v.place} max={v.epargne} onChange={set('place')} /></Curseur>
              <Curseur id="p-r" label="Rendement de la Bourse, par an" v={fmtPct(v.rendement, false)}><Range id="p-r" k="rendement" value={v.rendement} onChange={set('rendement')} /></Curseur></>}
            <p className="muted small">{h.epargne != null ? `Ta moyenne sur ${s.mois_observes} mois complets : ${fmtEur(h.epargne)} mis de côté par mois, dont ${fmtEur(h.place || 0)} en Bourse. Les gros achats ponctuels sont compris.` : "Pas encore assez d'historique pour connaître tes habitudes."}</p>
            {f && <button className="link plain" onClick={() => { setF(null); setQuery('') }}>Revenir à ma moyenne</button>}
          </section>
          {s.compte_courant > 0 && <section className="card"><h2>Argent qui dort</h2><div className="mid num">{fmtEur(s.compte_courant)}</div><small>sur tes comptes courants, sans rien rapporter. Avec {fmtPct(s.inflation, false)} d'inflation, cette somme perd environ {fmtEur(s.compte_courant * s.inflation / 100)} de pouvoir d'achat par an.</small></section>}
        </aside>
      </div>
      <div className="stack" style={{ marginTop: 24 }}>
        <Repli titre="Vivre de ton épargne" texte="Combien il faudrait pour ne plus dépendre d'un salaire">
          {s.cible == null ? <p className="muted" style={{ margin: 0 }}>Il me faut au moins 3 mois complets de dépenses pour l'estimer.</p> : <>
            <p style={{ marginTop: 0 }}>Tu dépenses environ {fmtEur(s.depenses_mensuelles)} par mois. En retirant {fmtPct(s.taux_retrait, false)} de ton patrimoine par an, il te faudrait <b className="num">{fmtEur(s.cible)}</b>.</p>
            <p>{s.annee_cible ? <>Avec les réglages ci-dessus, tu y arriverais vers <b>{s.annee_cible}</b>, une fois sur deux.</> : 'Avec les réglages ci-dessus, 30 ans ne suffisent pas.'}</p>
            <FanChart data={s.serie} target={s.cible} />
            <p className="muted small" style={{ marginBottom: 0 }}>Retirer 4 % par an est une règle courante, pas une garantie. Tes dépenses peuvent beaucoup changer, par exemple avec un loyer.</p></>}
        </Repli>
        <Repli titre="Comment c'est calculé" texte="Les hypothèses de cette projection">
          <p style={{ margin: 0 }}>Montants en euros d'aujourd'hui : {fmtPct(s.inflation, false)} d'inflation par an est déjà retiré. Seul l'argent placé ({fmtEur(s.en_bourse)}) suit la Bourse, avec des hausses et des baisses tirées au hasard dans {s.scenarios.toLocaleString('fr-FR')} scénarios. Tes comptes courants ne rapportent rien et tes livrets suivent les prix. Une projection n'est ni une promesse, ni un conseil.</p>
        </Repli>
      </div>
    </>
  )
}

function Curseur({ id, label, v, children }) {
  return <div className="curseur"><div className="spread"><label htmlFor={id}>{label}</label><b className="num">{v}</b></div>{children}</div>
}
