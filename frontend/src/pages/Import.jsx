import { useRef, useState } from 'react'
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
      <div className="topbar"><h1>Import Excel</h1>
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
              <input id="xlsx-path" className="input" placeholder="C:\Users\…\Documents\Mon patrimoine - import.xlsx" value={path} onChange={(e) => setPath(e.target.value)} />
              <button className="btn" onClick={fromPath} disabled={busy || !path.trim()}>Importer</button>
              <button className="btn primary" onClick={reload} disabled={busy || !status?.fichier_excel}>Réimporter</button>
            </div>
          </div>
        </section>
        <ErrorBox error={err} />
        {report && <Report r={report} />}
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
