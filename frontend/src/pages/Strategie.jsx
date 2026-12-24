import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, useApi, useApp, fmtEur, fmtPct, fmtDate, colorOf, DEMO } from '../lib.js'
import { Montant, Empty, ErrorBox, Repli, Skeleton } from '../components/ui.jsx'
import { Formulaire, ProjetsTabs } from './Objectifs.jsx'

const nombre = (v) => Number(String(v).replace(/\s/g, '').replace(',', '.')) || 0
const pct = (v) => `${Math.round(v)} %`
const chance = (v) => (v >= 99.5 ? 'plus de 99 %' : v < 0.5 ? 'moins de 1 %' : `${Math.round(v)} %`)
const duree = (n) => (n == null ? 'Sans date' : n === 0 ? 'Date atteinte' : n < 12 ? `Dans ${n} mois` : `Dans ${Math.round(n / 12 * 2) / 2} an${n >= 18 ? 's' : ''}`.replace('.', ','))

export default function Strategie() {
  const { status, bump } = useApp()
  const { data: s, error, reload } = useApi('/api/strategie')
  const [form, setForm] = useState(null) // null, { nom } ou une poche
  const titre = <div className="topbar"><h1>Projets</h1><ProjetsTabs /></div>
  if (status && !status.donnees) return <>{titre}<Empty /></>
  if (!s) return <>{titre}{error ? <ErrorBox error={error} /> : <Skeleton hero />}</>
  const fini = () => { setForm(null); reload(); bump() }
  const P = s.poches, m = s.mois, choisi = P.some((p) => p.part_visee != null)
  return (
    <>
      {titre}
      <ErrorBox error={error} />
      {P.length === 0 ? (form ? <Formulaire nom={form.nom} comptes={s.comptes} done={fini} cancel={() => setForm(null)} /> : (
        <div className="card empty"><h2>Range ton argent par poches</h2>
          <p className="muted">Pour chaque poche, tu choisis une date, un montant et la part que tu veux en Bourse. Braquet applique tes règles chaque mois et te montre ce qu'elles peuvent donner.</p>
          {!DEMO && <div className="row" style={{ justifyContent: 'center' }}>{['Voiture', 'Maison', 'Retraite', 'Plaisir', 'Autre'].map((n) => <button key={n} className="btn" onClick={() => setForm({ nom: n === 'Autre' ? '' : n })}>{n}</button>)}</div>}</div>)) : (
        <div className="home">
          <section className="home-main" aria-label="Ton virement du mois">
            <div className="muted">Chaque mois, selon tes règles</div>
            <Montant as="div" id="virement" className="big num" value={m.total} />
            <div className="change">{m.total <= 0 ? 'Ajoute un montant par mois à tes poches pour savoir où le mettre.' : choisi ? 'à répartir comme ci-dessous, sans rien vendre' : 'Choisis la part en Bourse de tes poches pour savoir où les mettre.'}</div>
            {m.total > 0 && choisi && <>
              <div className="split" role="img" aria-label={`${fmtEur(m.bourse)} en Bourse, ${fmtEur(m.sur)} en sûr`}>
                {m.bourse > 0 && <i style={{ flex: m.bourse, background: 'var(--accent)' }} />}{m.sur > 0 && <i style={{ flex: m.sur, background: 'var(--sur)' }} />}</div>
              <dl className="facts">
                <div><dt><span className="cle" style={{ background: 'var(--accent)' }} />En Bourse{m.habituel_bourse != null && <small>Aujourd'hui, tu y mets {fmtEur(m.habituel_bourse)} par mois en moyenne</small>}</dt><dd className="num">{fmtEur(m.bourse)}</dd></div>
                {s.lignes.filter((l) => l.achat > 0).map((l) => <div key={l.isin} className="sous"><dt>{l.nom}<small>{l.parts > 0 ? `${l.parts} part${l.parts > 1 ? 's' : ''} à ${fmtEur(l.cours, 2)}` : `moins d'une part (${fmtEur(l.cours, 2)})`}</small></dt><dd className="num">{fmtEur(l.achat)}</dd></div>)}
                <div><dt><span className="cle" style={{ background: 'var(--sur)' }} />À l'abri<small>Livret ou compte courant</small></dt><dd className="num">{fmtEur(m.sur)}</dd></div>
              </dl>
              {s.ecart_bourse != null && Math.abs(s.ecart_bourse) >= 50 && <p className="muted small">{s.ecart_bourse > 0 ? `Pour respecter tout de suite tes parts, il faudrait ${fmtEur(s.ecart_bourse)} de plus en Bourse.` : `Tes poches ont ${fmtEur(-s.ecart_bourse)} de plus en Bourse que tu ne le veux.`} Braquet rattrape l'écart avec tes virements, mois après mois.</p>}
            </>}
          </section>
          <aside className="home-side">
            <section className="card"><h2>Tes règles sont-elles respectées ?</h2>
              {s.controles.map((c) => <div key={c.nom} className="controle"><span className={'verdict ' + (c.ok ? 'ok' : 'non')} role="img" aria-label={c.ok ? 'Respecté' : 'À revoir'}>{c.ok ? '✓' : '!'}</span><span><b>{c.nom}</b><small>{c.texte}</small></span></div>)}
              {s.controles.length === 0 && <p className="muted small" style={{ margin: 0 }}>Choisis tes règles plus bas pour les suivre ici.</p>}</section>
            <section className="card"><h2>Argent sans poche</h2><div className="mid num">{fmtEur(Math.max(0, s.sans_poche.sur) + Math.max(0, s.sans_poche.en_bourse))}</div>
              <small>{fmtEur(Math.max(0, s.sans_poche.sur))} sur tes comptes et livrets, {fmtEur(Math.max(0, s.sans_poche.en_bourse))} en Bourse.</small></section>
          </aside>
        </div>)}

      {P.length > 0 && <section style={{ marginTop: 36 }}>
        <div className="card-title keep"><h2 className="titre">Tes poches</h2>{!DEMO && !form && <div className="row"><Link to="/jauges" className="btn primary">Régler les jauges</Link><button className="btn" onClick={() => setForm({ nom: '' })}>Ajouter une poche</button></div>}</div>
        {form && !form.id && <Formulaire comptes={s.comptes} done={fini} cancel={() => setForm(null)} />}
        <div className="stack">{P.map((p) => (form?.id === p.id
          ? <Formulaire key={p.id} p={p.app} comptes={s.comptes} done={fini} cancel={() => setForm(null)} />
          : <Poche key={p.id} p={p} edit={DEMO ? null : () => setForm(p.app)} />))}</div>
      </section>}

      <div className="stack" style={{ marginTop: 28 }}>
        {!DEMO && <Repli titre="Mes règles" texte="Réserve de sécurité, répartition de tes lignes, tolérance, notes"><Regles s={s} done={fini} /></Repli>}
        <Repli titre="Comment c'est calculé" texte="Les hypothèses, et leurs limites">
          <p style={{ marginTop: 0 }}>Chaque poche est simulée 2 000 fois jusqu'à sa date. La Bourse y rapporte {fmtPct(s.hypotheses.rendement, false)} par an en moyenne, avec de fortes hausses et baisses ({fmtPct(s.hypotheses.volatilite, false)} d'amplitude habituelle). La part à l'abri rapporte {fmtPct(s.regles.taux_sur, false)} par an, le taux que tu as choisi. Frais et impôts ne sont pas comptés.</p>
          <p style={{ marginBottom: 0 }}>Braquet applique tes choix et montre leurs conséquences possibles. Il ne te conseille pas de placement : la vraie Bourse peut faire moins bien que toutes ces simulations.</p></Repli>
      </div>
    </>
  )
}

function Poche({ p, edit }) {
  const r = p.resultat
  return (
    <section className="card">
      <div className="spread"><span className="grow"><b className="projet-nom"><i style={{ background: colorOf('poche', `projet-${p.id}`, p.app) }} />{p.nom}</b><small>{p.date ? `${duree(p.mois_restants)}, ${fmtDate(p.date, { month: 'long', year: 'numeric' })}` : 'Sans date'}{p.versement > 0 && `, ${fmtEur(p.versement)} par mois`}</small></span>
        <span className="amount num"><b>{fmtEur(p.actuel)}</b>{p.cible != null && <small>sur {fmtEur(p.cible)}</small>}</span></div>
      {p.actuel > 0 && <div className="jauge" role="img" aria-label={`${pct(p.part || 0)} en Bourse${p.part_visee != null ? `, ${pct(p.part_visee)} voulus` : ''}`}><i style={{ width: `${p.part || 0}%` }} />{p.part_visee != null && <em style={{ left: `${p.part_visee}%` }} />}</div>}
      <p style={{ margin: '8px 0 0' }}>{p.actuel > 0 ? <><b className="num">{pct(p.part || 0)}</b> en Bourse</> : 'Poche vide pour le moment'}{p.part_visee != null ? <>, <b className="num">{pct(p.part_visee)}</b> voulus{p.app.securiser > 0 && p.part_visee < p.app.bourse ? ` (tu sécurises : ${pct(p.app.bourse)} au départ)` : ''}.</> : '. Tu n\'as pas encore choisi la part à mettre en Bourse : touche Modifier.'}</p>
      {p.atteint ? <p style={{ marginBottom: 0 }}>Montant atteint : plus rien à verser.</p> : r && <p style={{ marginBottom: 0 }}>
        {r.chance != null && <>Tu atteins ton montant dans <b className="num">{chance(r.chance)}</b> des simulations. </>}
        {r.chance != null && r.chance < 80 && <>Pour y arriver 8 fois sur 10, il faudrait <b className="num">{fmtEur(Math.ceil(r.besoin))}</b> par mois. </>}
        {r.p10 === r.p90 ? <>Tu aurais <b className="num">{fmtEur(r.p50)}</b> à cette date.</> : <>Tu aurais entre <b className="num">{fmtEur(r.p10)}</b> et <b className="num">{fmtEur(r.p90)}</b> dans 8 cas sur 10, pour {fmtEur(r.verse)} versés.</>}</p>}
      {p.part_visee != null && !r && !p.atteint && <p className="muted small" style={{ marginBottom: 0 }}>Ajoute une date à venir pour voir ce que ta stratégie peut donner.</p>}
      {r && !p.atteint && <Choix p={p} />}
      {edit && <button className="class-btn" onClick={edit}>Modifier</button>}
    </section>
  )
}

function Choix({ p }) {
  const [open, setOpen] = useState(false)
  return <>
    <button className="class-btn" aria-expanded={open} onClick={() => setOpen(!open)} style={{ marginRight: 8 }}>{open ? 'Masquer la comparaison' : 'Comparer avec plus ou moins de Bourse'}</button>
    {open && <div className="table-wrap" style={{ marginBottom: 8 }}><table className="data serre">
      <thead><tr><th>En Bourse</th>{p.cible != null && <th className="r">Atteint</th>}<th className="r">Mauvais cas</th><th className="r large">Au milieu</th><th className="r">Perte</th></tr></thead>
      <tbody>{p.choix.map((c) => <tr key={c.bourse}><td className="num">{pct(c.bourse)}{c.bourse === p.app.bourse && <b> (toi)</b>}</td>{p.cible != null && <td className="r num">{chance(c.chance)}</td>}<td className="r num">{fmtEur(c.p10)}</td><td className="r num large">{fmtEur(c.p50)}</td><td className="r num">{pct(c.perte)}</td></tr>)}</tbody></table>
      <p className="muted small">Mauvais cas : 1 fois sur 10, tu as encore moins. Perte : le risque de finir sous les {fmtEur(p.resultat.verse)} mis de ta poche.</p></div>}
  </>
}

function Regles({ s, done }) {
  const r = s.regles
  const [v, setV] = useState({ mois: r.mois_securite ?? '', tol: r.tolerance, taux: r.taux_sur || '', notes: r.notes, lignes: Object.fromEntries(s.lignes.map((l) => [l.isin, r.lignes[l.isin] ?? ''])) })
  const [err, setErr] = useState(null)
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value })
  const tot = Object.values(v.lignes).reduce((a, x) => a + nombre(x), 0)
  const save = async (e) => {
    e.preventDefault(); setErr(null)
    const body = { mois_securite: nombre(v.mois), tolerance: nombre(v.tol), taux_sur: nombre(v.taux), notes: v.notes, lignes: Object.fromEntries(Object.entries(v.lignes).map(([k, x]) => [k, nombre(x)])) }
    try { await api('/api/strategie', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); done() } catch (x) { setErr(x) }
  }
  return (
    <form onSubmit={save} className="projet-form">
      <div className="champs">
        <label>Réserve de sécurité, en mois de dépenses<input className="input num" inputMode="decimal" placeholder="0" value={v.mois} onChange={set('mois')} /></label>
        <label>Taux de ta part à l'abri, en % par an<input className="input num" inputMode="decimal" placeholder="0" value={v.taux} onChange={set('taux')} /></label>
        <label>Écart accepté avant alerte, en points<input className="input num" inputMode="decimal" value={v.tol} onChange={set('tol')} /></label>
      </div>
      <p className="muted small">{s.depenses != null ? `Tu dépenses en moyenne ${fmtEur(s.depenses)} par mois. ` : ''}La réserve se compte sur l'argent sans poche. Pour le taux, mets celui de ton livret.</p>
      {s.lignes.length > 0 && <fieldset><legend>Répartition voulue de ta partie Bourse</legend>
        {s.lignes.map((l) => <div key={l.isin} className="spread cible"><label htmlFor={`l-${l.isin}`}>{l.nom} <span className="muted small">aujourd'hui {pct(l.part || 0)}</span></label>
          <span className="row" style={{ gap: 6 }}><input id={`l-${l.isin}`} className="input num" inputMode="decimal" style={{ width: 76, textAlign: 'right' }} placeholder="0" value={v.lignes[l.isin]} onChange={(e) => setV({ ...v, lignes: { ...v.lignes, [l.isin]: e.target.value } })} /> %</span></div>)}
        <p className="muted small">Total : {tot.toLocaleString('fr-FR')} % sur 100. Laisse vide pour ne pas suivre cette règle.</p></fieldset>}
      <label style={{ display: 'grid', gap: 6 }}>Mes principes, avec mes mots<textarea className="input" rows={3} maxLength={2000} placeholder="Par exemple : je ne vends pas quand ça baisse." value={v.notes} onChange={set('notes')} /></label>
      <ErrorBox error={err} />
      <button className="btn primary" style={{ marginTop: 12 }} disabled={tot > 0 && Math.abs(tot - 100) > 0.5}>Enregistrer mes règles</button>
    </form>
  )
}
