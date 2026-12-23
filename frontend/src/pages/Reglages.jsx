import { Link } from 'react-router-dom'
import { useApi, useApp, api, fmtDate, DEMO } from '../lib.js'
import { ErrorBox } from '../components/ui.jsx'
import { useState } from 'react'

const L = [['/banque', 'Mes banques', 'Relier un compte, synchroniser, ajouter un PEA ou un livret'],
  ['/import', 'Fichiers et téléphone', 'Excel facultatif, relevés CSV, accès depuis ton téléphone'],
  ['/bilan', 'Bilans', 'Ton mois en résumé et ton bilan complet, à imprimer ou en PDF']]

export default function Reglages() {
  const { status, bump } = useApp()
  const b = useApi(DEMO ? '/api/status' : '/api/banque')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState(null)
  const cours = async () => {
    setBusy(true); setErr(null)
    try {
      const r = await api('/api/prices/refresh', { method: 'POST' })
      if (r.erreurs?.length) setErr(new Error(`Cours introuvables : ${r.erreurs.map((e) => e.ticker).join(', ')}. Les derniers connus sont gardés.`)); else bump()
    } catch (e) { setErr(e) } finally { setBusy(false) }
  }
  const s = DEMO ? [] : b.data?.sessions || []
  return (
    <>
      <div className="topbar"><h1>Banques et réglages</h1></div>
      <div className="stack narrow">
        <section className="card">
          <div className="card-title"><h2>Cours de la Bourse</h2></div>
          <div className="spread" style={{ flexWrap: 'wrap' }}><span className="muted">{status?.cours_mis_a_jour ? `Mis à jour le ${fmtDate(status.cours_mis_a_jour.slice(0, 10))} à ${status.cours_mis_a_jour.slice(11, 16)}` : 'Jamais mis à jour'}</span>
            <button className="btn" onClick={cours} disabled={busy || DEMO}>{busy ? 'Mise à jour…' : 'Mettre à jour les cours'}</button></div>
          <ErrorBox error={err} />
        </section>
        <section className="card">
          <h2>Tes données</h2>
          {L.map(([to, t, d]) => (
            <Link key={to} to={to} className="money-row"><span className="grow"><b>{t}</b><small>{to === '/banque' && s.length ? s.map((x) => `${x.banque}${x.statut !== 'active' ? ' (accès expiré)' : ''}`).join(', ') : d}</small></span><span aria-hidden="true" className="muted">›</span></Link>))}
        </section>
      </div>
    </>
  )
}
