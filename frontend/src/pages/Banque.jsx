import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { api, useApi, useApp, fmtDate, DEMO } from '../lib.js'
import { ErrorBox } from '../components/ui.jsx'

const post = (path, body) => api(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

// La page est reconstruite après chaque mise à jour des données : le message doit survivre
let flash = null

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
  const [msg, setMsgState] = useState(flash)
  const setMsg = (m) => { flash = m; setMsgState(m) }
  useEffect(() => { const t = setTimeout(() => { flash = null }, 15000); return () => clearTimeout(t) }, [msg])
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
      .then((s) => { st.reload(); return doSync(`${s.banque} reliée. `) })
      .catch((x) => { setErr(x); st.reload() }).finally(() => setBusy(false))
  }, [params]) // eslint-disable-line react-hooks/exhaustive-deps

  async function run(fn) {
    setBusy(true); setErr(null); setMsg(null)
    try { await fn() } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  async function doSync(prefix = '') {
    const r = await post('/api/banque/synchro', {})
    setMsg(`${prefix}${r.crees ? `${r.crees} compte${r.crees > 1 ? 's créés' : ' créé'}. ` : ''}${r.comptes} compte${r.comptes > 1 ? 's' : ''} synchronisé${r.comptes > 1 ? 's' : ''} : ${r.mouvements} nouveau${r.mouvements > 1 ? 'x' : ''} mouvement${r.mouvements > 1 ? 's' : ''}, ${r.soldes} solde${r.soldes > 1 ? 's' : ''}.`
      + (r.erreurs?.length ? ` À revoir : ${r.erreurs.join(' ; ')}` : '') + (r.import && r.import.ok === false ? ' Le réimport a échoué : voir l\'écran Import.' : ''))
    st.reload(); bump()
  }
  const sync = () => run(() => doSync())

  const s = st.data
  const linked = s?.sessions?.some((x) => x.comptes.some((c) => c.id_compte || !c.ignore))
  return (
    <>
      <div className="topbar"><h1>Ma banque</h1>
        {s?.sessions?.length > 0 && <button className="btn primary" onClick={sync} disabled={busy || !linked}>{busy ? 'Synchronisation…' : 'Synchroniser maintenant'}</button>}</div>
      <div className="stack">
        {msg && <div className="alert ok">{msg}</div>}
        <ErrorBox error={err} />
        {s && <Config s={s} onSaved={st.reload} run={run} busy={busy} />}
        {s?.app_id && s.cle_trouvee && <Connect run={run} busy={busy} />}
        {s?.sessions?.map((x) => <Session key={x.session_id} x={x} comptes={s.comptes_braquet} reload={() => { st.reload(); bump() }} run={run} busy={busy} />)}
        {s && <Titres run={run} busy={busy} done={(m) => { setMsg(m); st.reload(); bump() }} />}
        {s && <Solde run={run} busy={busy} done={(m) => { setMsg(m); st.reload(); bump() }} />}
        <p className="muted small">Lecture seule : ton appli Enable Banking n'a que le service « Account Information ». Braquet crée tout seul un compte pour chaque compte trouvé ; l'Excel est facultatif. Pour un même compte, utilise soit la synchro, soit des exports CSV, pas les deux. Braquet resynchronise tout seul au lancement si la dernière synchro a plus de 6 heures.</p>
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
      {!x.comptes.length && x.statut === 'active' && <div className="alert">
        <strong>{x.banque} n'a transmis aucun compte.</strong> Le plus souvent, ce compte n'est pas encore lié à ton appli chez Enable Banking :
        <ol style={{ margin: '8px 0 0', paddingLeft: 20 }}>
          <li>Ouvre <a href="https://enablebanking.com/cp/applications" target="_blank" rel="noreferrer">tes applis Enable Banking</a> et ajoute ton compte {x.banque} aux comptes liés de l'appli.</li>
          <li>Reviens ici, choisis {x.banque} dans « Relier une banque », puis « Se connecter ». Cette liaison vide sera remplacée.</li>
        </ol></div>}
      {x.comptes.length > 0 && <div className="table-wrap">
        <table className="data">
          <thead><tr><th>Compte à la banque</th><th>Ranger dans</th><th className="r hide-sm">Dernière synchro</th></tr></thead>
          <tbody>{x.comptes.map((c) => (
            <tr key={c.uid}>
              <td><div style={{ fontWeight: 600 }}>{c.nom}</div><div className="muted small">{[c.iban, c.devise !== 'XXX' && c.devise].filter(Boolean).join(', ')}</div></td>
              <td><select className="select" aria-label={`Compte Braquet pour ${c.nom}`} value={c.id_compte || ''} disabled={busy} onChange={(e) => map(c.uid, e.target.value)}>
                <option value="">{c.ignore ? 'Ne pas importer' : c.id_compte ? 'Ne pas importer' : 'Créé à la prochaine synchro'}</option>
                {comptes.map((id) => <option key={id} value={id}>{id}</option>)}
              </select></td>
              <td className="r hide-sm">{c.dernier_synchro ? `${fmtDate(c.dernier_synchro.slice(0, 10))} ${c.dernier_synchro.slice(11, 16)}` : '—'}</td>
            </tr>))}</tbody>
        </table>
      </div>}
      <button className="btn" style={{ marginTop: 12 }} disabled={busy} onClick={forget}>Oublier cette banque</button>
    </section>
  )
}

// La DSP2 ne donne pas les titres : on colle le tableau des positions de la banque
function Titres({ run, busy, done }) {
  const [type, setType] = useState('PEA')
  const [etab, setEtab] = useState('')
  const [texte, setTexte] = useState('')
  const file = async (e) => {
    const f = e.target.files?.[0]
    if (!f) return
    const buf = await f.arrayBuffer()
    const utf = new TextDecoder('utf-8').decode(buf)
    setTexte(utf.includes('\uFFFD') ? new TextDecoder('windows-1252').decode(buf) : utf)
  }
  const go = () => run(async () => {
    const r = await post('/api/positions', { type, etablissement: etab, texte })
    if (r.import?.ok === false) throw new Error('Positions enregistrées, mais l\'import a échoué : voir l\'écran Import.')
    done(`${r.lignes} ligne${r.lignes > 1 ? 's' : ''} enregistrée${r.lignes > 1 ? 's' : ''}, ${r.valeur.toLocaleString('fr-FR', { style: 'currency', currency: 'EUR' })} de titres.`
      + (r.sans_cours.length ? ` Pas de cours automatique pour : ${r.sans_cours.join(', ')} (le cours collé sert).` : '')
      + (r.avertissements.length ? ` À revoir : ${r.avertissements.join(' ')}` : ''))
    setTexte('')
  })
  return (
    <section className="card">
      <h2>PEA et autres comptes-titres</h2>
      <p className="small muted" style={{ marginTop: 0 }}>Les banques n'ont pas à partager les titres par ce canal. Sur leur site, ouvre tes positions, puis choisis le fichier CSV exporté ou copie le tableau, titres des colonnes compris. Recommence après un achat ou une vente : Braquet en déduit le mouvement. Les cours se mettent à jour seuls.</p>
      <div className="row path-row">
        <select className="select" aria-label="Type de compte" value={type} onChange={(e) => setType(e.target.value)}>{['PEA', 'CTO', 'PER', 'PERCOL', 'PEE', 'Assurance-vie'].map((t) => <option key={t}>{t}</option>)}</select>
        <input className="input bank-select" aria-label="Établissement" placeholder="Établissement, ex. Boursorama" value={etab} onChange={(e) => setEtab(e.target.value)} />
        <input type="file" accept=".csv,.txt" aria-label="Fichier des positions" className="input bank-select" onChange={file} />
      </div>
      <textarea className="input num" rows={5} aria-label="Tableau des positions" placeholder="…ou colle ici le tableau des positions" value={texte} onChange={(e) => setTexte(e.target.value)} style={{ margin: '10px 0' }} />
      <button className="btn primary" disabled={busy || !texte.trim() || !etab.trim()} onClick={go}>Enregistrer les positions</button>
    </section>
  )
}

function Solde({ run, busy, done }) {
  const [type, setType] = useState('Livret A')
  const [etab, setEtab] = useState('')
  const [solde, setSolde] = useState('')
  const n = Number(solde.replace(/[\s\u202f€]/g, '').replace(',', '.'))
  const go = () => run(async () => {
    await post('/api/solde', { type, etablissement: etab, solde: n })
    done(`${type} ${etab} : solde du jour enregistré.`); setSolde('')
  })
  return (
    <section className="card">
      <h2>Livret ou épargne salariale absents de la banque</h2>
      <div className="row path-row">
        <select className="select" aria-label="Type d'épargne" value={type} onChange={(e) => setType(e.target.value)}>{['Livret A', 'LDDS', 'Livret', 'PERCOL', 'PEE', 'PER', 'Assurance-vie'].map((t) => <option key={t}>{t}</option>)}</select>
        <input className="input bank-select" aria-label="Établissement de l'épargne" placeholder="Établissement" value={etab} onChange={(e) => setEtab(e.target.value)} />
        <input className="input bank-select" inputMode="decimal" aria-label="Solde du jour en euros" placeholder="Solde du jour en €" value={solde} onChange={(e) => setSolde(e.target.value)} />
        <button className="btn" disabled={busy || !etab.trim() || !solde.trim() || Number.isNaN(n)} onClick={go}>Enregistrer le solde</button>
      </div>
      <p className="small" style={{ marginBottom: 0 }}><Link to="/patrimoine?vue=soldes" className="sec-link">Voir et corriger mes soldes saisis</Link></p>
    </section>
  )
}
