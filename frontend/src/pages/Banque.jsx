import { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api, useApi, useApp, fmtDate, DEMO } from '../lib.js'
import { ErrorBox } from '../components/ui.jsx'

const post = (path, body) => api(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

// Connexion bancaire Enable Banking : lecture seule, clé privée sur le PC, synchro vers Relevés/<id_compte>/
export default function Banque() {
  return DEMO ? <Demo /> : <Live />
}

function Demo() {
  return (
    <>
      <div className="topbar"><h1>Ma banque</h1></div>
      <section className="card"><p className="small muted" style={{ margin: 0 }}>Sur ton PC, Braquet récupère tes soldes et tes opérations par Enable Banking, en lecture seule. Désactivé dans la démo en ligne.</p></section>
    </>)
}

function Live() {
  const { bump } = useApp()
  const nav = useNavigate()
  const [params] = useSearchParams()
  const st = useApi('/api/banque')
  const [err, setErr] = useState(null)
  const [msg, setMsg] = useState(null)
  const [busy, setBusy] = useState(false)
  const done = useRef(false)

  // retour de la banque : #/banque?code=…&state=…
  useEffect(() => {
    if (done.current) return
    const code = params.get('code'), state = params.get('state'), e = params.get('error')
    if (!code && !e) return
    done.current = true
    nav('/banque', { replace: true })
    if (e) { setErr(new Error(`La banque a refusé ou annulé l'accès (${params.get('error_description') || e}).`)); return }
    setBusy(true)
    post('/api/banque/session', { code, state })
      .then((s) => { setMsg(`${s.banque} reliée : ${s.comptes.length} compte${s.comptes.length > 1 ? 's' : ''}. Choisis ci-dessous où ranger chacun, puis synchronise.`); st.reload() })
      .catch(setErr).finally(() => setBusy(false))
  }, [params]) // eslint-disable-line react-hooks/exhaustive-deps

  async function run(fn) {
    setBusy(true); setErr(null); setMsg(null)
    try { await fn() } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  const sync = () => run(async () => {
    const r = await post('/api/banque/synchro', {})
    setMsg(`${r.comptes} compte${r.comptes > 1 ? 's' : ''} synchronisé${r.comptes > 1 ? 's' : ''} : ${r.mouvements} nouveau${r.mouvements > 1 ? 'x' : ''} mouvement${r.mouvements > 1 ? 's' : ''}, ${r.soldes} solde${r.soldes > 1 ? 's' : ''}.`
      + (r.erreurs?.length ? ` À revoir : ${r.erreurs.join(' ; ')}` : '') + (r.import && r.import.ok === false ? ' Le réimport a échoué : voir l\'écran Import.' : ''))
    st.reload(); bump()
  })

  const s = st.data
  const linked = s?.sessions?.some((x) => x.comptes.some((c) => c.id_compte))
  return (
    <>
      <div className="topbar"><h1>Ma banque</h1>
        {s?.sessions?.length > 0 && <button className="btn primary" onClick={sync} disabled={busy || !linked}>{busy ? 'Synchronisation…' : 'Synchroniser maintenant'}</button>}</div>
      <div className="stack">
        {msg && <div className="alert ok">{msg}</div>}
        <ErrorBox error={err} />
        {s && <Config s={s} onSaved={st.reload} run={run} busy={busy} />}
        {s?.app_id && s.cle_trouvee && <Connect run={run} busy={busy} />}
        {s?.sessions?.map((x) => <Session key={x.session_id} x={x} comptes={s.comptes_braquet} reload={st.reload} run={run} busy={busy} />)}
        <p className="muted small">Lecture seule : ton appli Enable Banking n'a que le service « Account Information ». Les opérations sont rangées dans Relevés/&lt;id_compte&gt;/banque-….csv et s'ajoutent à chaque import, sans doublon. Pour un même compte, utilise soit la synchro, soit des exports CSV, pas les deux. Braquet resynchronise tout seul au lancement si la dernière synchro a plus de 6 heures.</p>
      </div>
    </>
  )
}

function Config({ s, onSaved, run, busy }) {
  const [id, setId] = useState(s.app_id || '')
  return (
    <section className="card">
      <h2>1. Ton appli Enable Banking</h2>
      <div className="row path-row" style={{ flexWrap: 'nowrap' }}>
        <label htmlFor="eb-id" className="small">Identifiant</label>
        <input id="eb-id" className="input num" placeholder="12345678-abcd-…" value={id} onChange={(e) => setId(e.target.value)} />
        <button className="btn" disabled={busy || !id.trim()} onClick={() => run(async () => { await post('/api/banque/config', { app_id: id }); onSaved() })}>Enregistrer</button>
      </div>
      <p className="small" style={{ marginBottom: 0 }}>
        {s.cle_trouvee ? <span className="pill up">✓ clé privée trouvée</span>
          : <>Clé privée introuvable : copie le fichier <strong>.pem</strong> téléchargé à l'inscription dans <span className="num">{s.dossier_cle}</span>, puis vérifie à nouveau. Ne l'envoie à personne.</>}
      </p>
    </section>
  )
}

function Connect({ run, busy }) {
  const [pays, setPays] = useState('FR')
  const banks = useApi(`/api/banque/banques?pays=${pays}`)
  const [bank, setBank] = useState('')
  const go = () => run(async () => {
    const r = await post('/api/banque/connexion', { banque: bank, pays, retour: window.location.origin })
    window.location.href = r.url
  })
  return (
    <section className="card">
      <h2>2. Relier une banque</h2>
      <ErrorBox error={banks.error} />
      <div className="row path-row" style={{ flexWrap: 'nowrap' }}>
        <select className="select" aria-label="Pays" value={pays} onChange={(e) => { setPays(e.target.value); setBank('') }}>
          {['FR', 'BE', 'DE', 'ES', 'IT', 'LU', 'NL'].map((p) => <option key={p}>{p}</option>)}
        </select>
        <select className="select bank-select" aria-label="Banque" value={bank} onChange={(e) => setBank(e.target.value)}>
          <option value="">{banks.loading ? 'Chargement des banques…' : 'Choisir ta banque…'}</option>
          {(banks.data || []).map((b) => <option key={b.nom} value={b.nom}>{b.nom}{b.jours_max ? ` (accès ${b.jours_max} jours)` : ''}</option>)}
        </select>
        <button className="btn primary" disabled={busy || !bank} onClick={go}>Se connecter</button>
      </div>
      <p className="small muted" style={{ marginBottom: 0 }}>Tu vas t'identifier sur le site de ta banque, puis revenir ici. Braquet ne voit jamais ton mot de passe.</p>
    </section>
  )
}

function Session({ x, comptes, reload, run, busy }) {
  const map = (uid, id_compte) => run(async () => { await post('/api/banque/comptes', { uid, id_compte: id_compte || null }); reload() })
  const forget = () => run(async () => { await api(`/api/banque/sessions/${encodeURIComponent(x.session_id)}`, { method: 'DELETE' }); reload() })
  const warn = x.statut !== 'active' || (x.jours_restants != null && x.jours_restants < 14)
  return (
    <section className="card">
      <div className="card-title"><h2>{x.banque}</h2>
        <span className={'small' + (warn ? '' : ' muted')} style={warn ? { color: 'var(--warning)' } : undefined}>
          {x.statut !== 'active' ? 'Accès expiré : relie à nouveau ta banque' : x.jours_restants != null ? `Accès valable encore ${x.jours_restants} jours` : ''}
        </span></div>
      <div className="table-wrap">
        <table className="data">
          <thead><tr><th>Compte à la banque</th><th>Ranger dans</th><th className="r hide-sm">Dernière synchro</th></tr></thead>
          <tbody>{x.comptes.map((c) => (
            <tr key={c.uid}>
              <td><div style={{ fontWeight: 600 }}>{c.nom}</div><div className="muted small">{[c.iban, c.devise].filter(Boolean).join(', ')}</div></td>
              <td><select className="select" aria-label={`Compte Braquet pour ${c.nom}`} value={c.id_compte || ''} disabled={busy} onChange={(e) => map(c.uid, e.target.value)}>
                <option value="">Ne pas importer</option>
                {comptes.map((id) => <option key={id} value={id}>{id}</option>)}
              </select></td>
              <td className="r hide-sm">{c.dernier_synchro ? `${fmtDate(c.dernier_synchro.slice(0, 10))} ${c.dernier_synchro.slice(11, 16)}` : '—'}</td>
            </tr>))}</tbody>
        </table>
      </div>
      <button className="btn" style={{ marginTop: 12 }} disabled={busy} onClick={forget}>Oublier cette banque</button>
    </section>
  )
}
