import { useEffect, useRef, useState } from 'react'
import QRCode from 'qrcode'
import { Link } from 'react-router-dom'
import { api, useApi, useApp, fmtDate, DEMO, BASE } from '../lib.js'
import { ErrorBox } from '../components/ui.jsx'

export default function Import() {
  const { status, bump } = useApp()
  const history = useApi('/api/imports')
  const [report, setReport] = useState(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const [over, setOver] = useState(false)
  const [path, setPath] = useState(status?.fichier_excel || '')
  const input = useRef(null)

  async function run(fn) {
    setBusy(true); setErr(null); setReport(null)
    try {
      const r = await fn()
      setReport(r)
      history.reload()
      if (r.ok !== false) bump()
    } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  const upload = (file) => run(() => {
    const fd = new FormData(); fd.append('file', file)
    return api('/api/import', { method: 'POST', body: fd })
  })
  const fromPath = () => run(() => api('/api/import/path', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path }) }))
  const reload = () => run(() => api('/api/import/reload', { method: 'POST' }))
  const prices = () => run(async () => ({ cours: await api('/api/prices/refresh', { method: 'POST' }) }))

  return (
    <>
      <div className="topbar"><h1>Fichiers et téléphone</h1>
        <div className="row"><a className="btn" href={DEMO ? `${BASE}modele-vierge.xlsx` : '/api/template'}>Télécharger le modèle vierge</a>
          <button className="btn" onClick={prices} disabled={busy}>Mettre à jour les cours</button></div></div>
      <div className="stack">
        <section className="card">
          <h2>Importer le classeur</h2>
          <div className={'drop' + (over ? ' over' : '')} role="button" tabIndex={0}
            onClick={() => input.current?.click()} onKeyDown={(e) => e.key === 'Enter' && input.current?.click()}
            onDragOver={(e) => { e.preventDefault(); setOver(true) }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files[0]; if (f) upload(f) }}>
            <strong>{busy ? 'Import en cours…' : 'Dépose ton fichier .xlsx ici'}</strong>
            <div className="muted small">ou clique pour le choisir. Rien n'est enregistré tant qu'il reste une erreur.</div>
            <input ref={input} type="file" accept=".xlsx,.xlsm" hidden onChange={(e) => e.target.files[0] && upload(e.target.files[0])} />
          </div>
          <div style={{ marginTop: 16 }}>
            <label className="small muted" htmlFor="xlsx-path">Ou retiens son emplacement sur ton PC pour le réimporter en un clic</label>
            <div className="row path-row" style={{ marginTop: 6, flexWrap: 'nowrap' }}>
              <input id="xlsx-path" className="input" placeholder="C:\Users\…\Documents\Braquet - import.xlsx" value={path} onChange={(e) => setPath(e.target.value)} />
              <button className="btn" onClick={fromPath} disabled={busy || !path.trim()}>Importer</button>
              <button className="btn primary" onClick={reload} disabled={busy || !status?.fichier_excel}>Réimporter</button>
            </div>
          </div>
        </section>
        <ErrorBox error={err} />
        {report && <Report r={report} />}
        <section className="card spread" style={{ flexWrap: 'wrap' }}>
          <div><h2 style={{ margin: 0 }}>Ma banque</h2><p className="small muted" style={{ margin: '4px 0 0' }}>Soldes et opérations récupérés automatiquement par Enable Banking, en lecture seule.</p></div>
          <Link to="/banque" className="btn primary">Relier ou synchroniser</Link>
        </section>
        <Telephone />
        <Releves onImported={(r) => { setReport(r); history.reload(); if (r.ok !== false) bump() }} />
        <section className="card table-wrap">
          <h2>Historique des imports</h2>
          {history.data?.length ? (
            <table className="data">
              <thead><tr><th>Date</th><th className="hide-sm">Fichier</th><th>Résultat</th><th className="r">Erreurs</th><th className="r hide-sm">Avertissements</th></tr></thead>
              <tbody>{history.data.map((h) => (
                <tr key={h.id}><td className="num">{fmtDate(h.date.slice(0, 10))} {h.date.slice(11, 16)}</td><td className="hide-sm">{h.fichier}</td>
                  <td>{h.ok ? <span className="pill up">✓ importé</span> : <span className="pill down">✕ refusé</span>}</td>
                  <td className="r">{h.erreurs}</td><td className="r hide-sm">{h.avertissements}</td></tr>))}
              </tbody>
            </table>
          ) : <div className="muted small">Aucun import pour l'instant.</div>}
        </section>
      </div>
    </>
  )
}

function Report({ r }) {
  return (
    <section className="card stack">
      {r.ok === true && <div className="alert ok">✓ Import réussi : {Object.entries(r.lignes || {}).filter(([, n]) => n).map(([k, n]) => `${n} ${k}`).join(', ')}.</div>}
      {r.ok === false && <div className="alert err">✕ Import refusé : corrige les {r.erreurs.length} erreur{r.erreurs.length > 1 ? 's' : ''} ci-dessous puis réimporte. Les données précédentes sont conservées.</div>}
      {[['Erreurs', r.erreurs], ['Avertissements', r.avertissements]].map(([t, rows]) => rows?.length ? (
        <div key={t} className="table-wrap"><h3>{t}</h3>
          <table className="data"><thead><tr><th>Onglet</th><th className="r">Ligne</th><th>Colonne</th><th>Message</th></tr></thead>
            <tbody>{rows.map((e, i) => <tr key={i}><td>{e.onglet}</td><td className="r">{e.ligne ?? ''}</td><td>{e.colonne ?? ''}</td><td>{e.message}</td></tr>)}</tbody></table></div>) : null)}
      {r.cours && (
        <div className="small">
          <strong>Cours</strong> : {r.cours.ok.length} ticker{r.cours.ok.length > 1 ? 's' : ''} mis à jour
          {r.cours.ok.length > 0 && <> ({r.cours.ok.map((c) => `${c.ticker} ${c.dernier.toLocaleString('fr-FR')} € au ${fmtDate(c.date)}`).join(' · ')})</>}
          {r.cours.erreurs.length > 0 && <div className="alert" style={{ marginTop: 8 }}>{r.cours.erreurs.map((e) => `${e.ticker} : ${e.message}`).join(' · ')}</div>}
        </div>
      )}
    </section>
  )
}

const GENRE = { mouvements: 'Mouvements (Budget)', operations: 'Opérations de bourse', soldes: 'Soldes' }

function Releves({ onImported }) {
  const { data, reload } = useApi(DEMO ? '/api/status' : '/api/releves')
  const [compte, setCompte] = useState('')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState(null)
  const [err, setErr] = useState(null)
  const file = useRef(null)
  async function send() {
    const f = file.current?.files?.[0]
    if (!f || !compte) return
    setBusy(true); setErr(null); setMsg(null)
    try {
      const fd = new FormData(); fd.append('compte', compte); fd.append('file', f)
      const r = await api('/api/releves', { method: 'POST', body: fd })
      setMsg(`${r.fichier} : ${r.lignes} ligne${r.lignes > 1 ? 's' : ''} lue${r.lignes > 1 ? 's' : ''} (${GENRE[r.genre]}).${r.message ? ' ' + r.message : ''}`)
      if (r.import) onImported(r.import)
      if (file.current) file.current.value = ''
      reload()
    } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  const files = DEMO ? [] : data?.fichiers || []
  return (
    <section className="card">
      <h2>Relevés CSV de ta banque et de ton courtier</h2>
      <p className="small muted" style={{ marginTop: 0 }}>
        Exporte tes opérations en CSV depuis l'espace client de ta banque, puis ajoute-les ici. Un relevé de compte courant alimente le Budget ;
        un historique de PEA ou de compte-titres (avec ISIN ou quantité) alimente les Opérations. Les exports qui se recouvrent ne créent pas de doublon.
      </p>
      {DEMO ? <div className="alert">Désactivé dans la démo en ligne : sur ton PC, les fichiers vont dans un dossier « Relevés » à côté de ton classeur, un sous-dossier par id_compte.</div> : <>
        <div className="row path-row" style={{ flexWrap: 'nowrap' }}>
          <label className="small" htmlFor="rl-compte">Compte</label>
          <select id="rl-compte" className="select" value={compte} onChange={(e) => setCompte(e.target.value)} style={{ minWidth: 150 }}>
            <option value="">Choisir…</option>
            {(data?.comptes || []).map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <input ref={file} type="file" accept=".csv" aria-label="Fichier CSV" className="input" />
          <button className="btn primary" onClick={send} disabled={busy || !compte}>{busy ? 'Ajout…' : 'Ajouter le relevé'}</button>
        </div>
        {msg && <div className="alert ok" style={{ marginTop: 12 }}>{msg}</div>}
        <ErrorBox error={err} />
        <p className="small muted">Dossier : <span className="num">{data?.dossier}</span>. Tu peux aussi y déposer les fichiers à la main (un sous-dossier par id_compte), puis réimporter.</p>
        {files.length > 0 && (
          <div className="table-wrap">
            <table className="data">
              <thead><tr><th>Compte</th><th>Fichier</th><th className="hide-sm">Contenu</th><th className="r">Lignes</th><th className="r hide-sm">Période</th></tr></thead>
              <tbody>{files.map((f) => (
                <tr key={f.compte + f.fichier}><td>{f.compte}</td>
                  <td>{f.fichier}{f.avertissements?.length > 0 && <div className="small" style={{ color: 'var(--warning)' }}>{f.avertissements[0]}</div>}</td>
                  <td className="hide-sm muted">{GENRE[f.genre] || 'illisible'}</td><td className="r">{f.lignes}</td>
                  <td className="r hide-sm">{f.debut ? `${fmtDate(f.debut)} au ${fmtDate(f.fin)}` : '—'}</td></tr>))}</tbody>
            </table>
          </div>)}
      </>}
    </section>
  )
}

// Ouvrir Braquet sur son téléphone : Tailscale Serve publie l'app en HTTPS pour ses seuls appareils
function Telephone() {
  const { data: t, reload } = useApi(DEMO ? '/api/status' : '/api/acces')
  const [qr, setQr] = useState('')
  const url = !DEMO && t?.adresse
  useEffect(() => {
    if (!url) return
    QRCode.toString(url, { type: 'svg', margin: 1, color: { dark: '#000000', light: '#f4f4f5' } }).then(setQr).catch(() => setQr(''))
  }, [url])
  const onPhone = typeof location !== 'undefined' && location.hostname.endsWith('.ts.net')
  let body
  if (DEMO) body = <p className="small muted" style={{ margin: 0 }}>Sur ton PC, Braquet se partage avec ton téléphone grâce à Tailscale, un réseau privé entre tes appareils : rien n'est ouvert sur internet.</p>
  else if (onPhone) body = <div className="alert ok">Tu utilises déjà Braquet à distance, par Tailscale. Ajoute la page à ton écran d'accueil pour l'ouvrir comme une appli.</div>
  else if (!t) body = null
  else if (!t.installe) body = (
    <ol className="small steps">
      <li>Installe Tailscale sur ce PC (tailscale.com/download) et sur ton téléphone (App Store ou Google Play).</li>
      <li>Connecte-toi avec le même compte sur les deux.</li>
      <li>Double-clique sur <strong>telephone.bat</strong> dans le dossier de Braquet, une seule fois.</li>
    </ol>)
  else if (!t.connecte) body = <div className="alert">Tailscale est installé mais pas connecté sur ce PC : ouvre Tailscale et connecte-toi, puis vérifie à nouveau.</div>
  else if (!t.partage_actif) body = (
    <p className="small" style={{ margin: 0 }}>Tailscale est connecté{t.machine ? ` (${t.machine})` : ''}. Double-clique sur <strong>telephone.bat</strong> dans le dossier de Braquet : il lance <span className="num">{t.commande}</span>, une seule fois.</p>)
  else body = (
    <div className="phone-row">
      {qr && <div className="qr" aria-label="QR code de l'adresse" dangerouslySetInnerHTML={{ __html: qr }} />}
      <div>
        <div className="small muted">Adresse à ouvrir sur ton téléphone, Tailscale activé</div>
        <div className="num" style={{ fontWeight: 650, wordBreak: 'break-all', margin: '4px 0 10px' }}>{t.adresse}</div>
        {t.ancienne_adresse ? <div className="alert">Ce PC a changé de nom dans Tailscale : relance <strong>telephone.bat</strong> pour partager la nouvelle adresse.</div>
          : t.essai && !t.essai.ok ? <div className="alert">Cette adresse ne répond pas, même depuis ce PC ({t.essai.erreur}). Relance <strong>telephone.bat</strong>, puis vérifie à nouveau.</div>
            : t.telephones?.length === 0 ? <div className="alert">Aucun téléphone sur ton compte Tailscale : installe l'app Tailscale dessus et connecte-toi avec le même compte que sur ce PC.</div>
              : t.telephones?.every((x) => !x.en_ligne) ? <div className="alert">{t.telephones.map((x) => x.nom).join(', ')} : pas connecté à Tailscale. Ouvre l'app Tailscale dessus et active-la.</div>
                : t.telephones && <p className="small" style={{ margin: '0 0 10px' }}><span className="pill up">✓ {t.telephones.filter((x) => x.en_ligne).map((x) => x.nom).join(', ')} connecté</span></p>}
        <ul className="small muted" style={{ margin: 0, paddingLeft: 18 }}>
          <li>Scanne le QR code, puis « Ajouter à l'écran d'accueil » pour l'avoir comme une appli.</li>
          <li>Ce PC doit être allumé, avec Braquet lancé. <strong>demarrage-auto.bat</strong> le lance à chaque ouverture de session.</li>
          <li>Seuls tes appareils connectés à ton compte Tailscale peuvent ouvrir cette adresse.</li>
        </ul>
      </div>
    </div>)
  return (
    <section className="card">
      <div className="card-title"><h2>Sur ton téléphone</h2>{!DEMO && !onPhone && <button className="btn" onClick={reload}>Vérifier à nouveau</button>}</div>
      {body}
    </section>
  )
}
