import { useState } from 'react'
import { api, fmtEur } from '../lib.js'
import { ErrorBox } from '../components/ui.jsx'

const nombre = (v) => Number(String(v).replace(/\s/g, '').replace(',', '.')) || 0
const pct = (v) => `${Math.round(v)} %`

export default function Regles({ s, done }) {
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
