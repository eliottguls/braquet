import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, useApi, useApp, fmtEur, fmtDate } from '../lib.js'
import { ErrorBox } from './ui.jsx'

// La page est reconstruite après chaque changement : le message doit survivre
let flash = null
const jour = () => new Date().toLocaleDateString('sv')

export default function SoldesSaisis() {
  const { bump } = useApp()
  const { data, error } = useApi('/api/soldes')
  const [msg] = useState(() => { const m = flash; flash = null; return m })
  const fini = (m) => { flash = m; bump() }
  return (
    <div className="stack">
      {msg && <div className="alert ok" role="status">{msg}</div>}
      <ErrorBox error={error} />
      {data?.comptes.length === 0 && <div className="card empty"><h2>Aucun solde saisi à la main</h2><p className="muted">Pour un livret ou une épargne que ta banque ne transmet pas, saisis son solde dans Banques et réglages.</p></div>}
      {data?.comptes.map((c) => <Compte key={c.id_compte} c={c} fini={fini} />)}
      {data && <p className="muted small">Les comptes reliés à ta banque se mettent à jour tout seuls et ne sont pas dans cette liste. <Link to="/banque" className="sec-link">Ajouter un autre compte</Link></p>}
    </div>
  )
}

function Compte({ c, fini }) {
  const [ouvert, setOuvert] = useState(null) // null, 'nouveau', { corriger: date } ou { supprimer: date }
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)
  const seul = c.saisies.length === 1
  const ouvrir = (x) => { setErr(null); setOuvert(x) }
  const appel = async (path, opts, m) => {
    setBusy(true); setErr(null)
    try { await api(path, opts); fini(m) } catch (e) { setErr(e); setBusy(false) }
  }
  const url = `/api/soldes/${encodeURIComponent(c.id_compte)}`
  const enregistrer = (date, solde, ancienne) => appel(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ date, solde, ancienne }) }, `${c.nom} : ${fmtEur(solde, 2)} au ${fmtDate(date)}.`)
  const supprimer = (date) => appel(`${url}/${date}`, { method: 'DELETE' }, seul ? `${c.nom} supprimé.` : `${c.nom} : solde du ${fmtDate(date)} supprimé.`)
  return (
    <section className="card">
      <div className="spread"><h2 style={{ margin: 0 }}>{c.nom}</h2>{ouvert !== 'nouveau' && <button className="btn" onClick={() => ouvrir('nouveau')}>Nouveau solde</button>}</div>
      <ErrorBox error={err} />
      {ouvert === 'nouveau' && <Saisie date={jour()} busy={busy} ok={(d, v) => enregistrer(d, v, null)} annuler={() => ouvrir(null)} />}
      <div className="saisies">{c.saisies.map((s) => <div key={s.date}>
        {ouvert?.corriger === s.date ? <Saisie date={s.date} solde={s.solde} busy={busy} ok={(d, v) => enregistrer(d, v, s.date)} annuler={() => ouvrir(null)} />
          : <div className="spread"><span className="grow"><b className="num">{fmtEur(s.solde, 2)}</b><small>au {fmtDate(s.date)}</small></span>
            <span className="row"><button className="class-btn" aria-label={`Corriger le solde du ${fmtDate(s.date)}`} onClick={() => ouvrir({ corriger: s.date })}>Corriger</button>
              <button className="class-btn" aria-label={`Supprimer le solde du ${fmtDate(s.date)}`} onClick={() => ouvrir({ supprimer: s.date })}>Supprimer</button></span></div>}
        {ouvert?.supprimer === s.date && <div className="ask"><p style={{ marginTop: 0 }}>{seul ? `C'est le seul solde de ce compte : « ${c.nom} » disparaîtra de ton patrimoine.` : `Supprimer le solde du ${fmtDate(s.date)} ?`}</p>
          <div className="row"><button className="btn danger" disabled={busy} onClick={() => supprimer(s.date)}>{seul ? 'Supprimer le compte' : 'Supprimer ce solde'}</button><button className="btn" onClick={() => ouvrir(null)}>Annuler</button></div></div>}
      </div>)}</div>
    </section>
  )
}

function Saisie({ date, solde, ok, annuler, busy }) {
  const [d, setD] = useState(date)
  const [v, setV] = useState(solde == null ? '' : String(solde).replace('.', ','))
  const n = Number(v.replace(/[\s\u202f€]/g, '').replace(',', '.'))
  return (
    <form className="projet-form" style={{ margin: '12px 0' }} onSubmit={(e) => { e.preventDefault(); ok(d, n) }}>
      <div className="champs"><label>Solde, en euros<input className="input num" inputMode="decimal" autoFocus value={v} onChange={(e) => setV(e.target.value)} /></label>
        <label>À la date du<input className="input" type="date" required max={jour()} value={d} onChange={(e) => setD(e.target.value)} /></label></div>
      <div className="row" style={{ marginTop: 12 }}><button className="btn primary" disabled={busy || !v.trim() || !Number.isFinite(n) || !d}>Enregistrer</button><button type="button" className="btn" onClick={annuler}>Annuler</button></div>
    </form>
  )
}
