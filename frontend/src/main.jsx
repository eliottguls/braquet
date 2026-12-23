import { StrictMode, useState, useEffect, useCallback } from 'react'
import { createRoot } from 'react-dom/client'
import { HashRouter, NavLink, Route, Routes } from 'react-router-dom'
import '@fontsource-variable/archivo/standard.css'
import './styles.css'
import { AppCtx, api, fmtDate, DEMO, setDiscret } from './lib.js'
import Synthese from './pages/Synthese.jsx'
import Patrimoine from './pages/Patrimoine.jsx'
import Compte from './pages/Compte.jsx'
import Objectifs from './pages/Objectifs.jsx'
import Analyse from './pages/Analyse.jsx'
import Import from './pages/Import.jsx'
import Budget from './pages/Budget.jsx'
import Bilan from './pages/Bilan.jsx'
import Titre from './pages/Titre.jsx'

const I = {
  synth: <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><rect x="3" y="3" width="7" height="9" rx="2"/><rect x="14" y="3" width="7" height="5" rx="2"/><rect x="14" y="12" width="7" height="9" rx="2"/><rect x="3" y="16" width="7" height="5" rx="2"/></svg>,
  patri: <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M3 10l9-6 9 6"/><path d="M5 10v9h14v-9"/><path d="M9 19v-5h6v5"/></svg>,
  budget: <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 10h18M16 14.5h2"/><path d="M6 6l9-3 1.5 3"/></svg>,
  goal: <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/></svg>,
  analyse: <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/></svg>,
  eye: <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/></svg>,
  eyeOff: <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round"><path d="M10.6 5.1A10.8 10.8 0 0 1 12 5c6.4 0 10 7 10 7a17 17 0 0 1-2.6 3.4M6.6 6.6C3.8 8.4 2 12 2 12s3.6 7 10 7c1.8 0 3.4-.5 4.8-1.3"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/><path d="M3 3l18 18"/></svg>,
  import: <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M12 3v12M7 10l5 5 5-5"/><path d="M4 17v3h16v-3"/></svg>,
}

function App() {
  const [period, setPeriod] = useState(() => localStorage.getItem('periode') || '1A')
  const [view, setView] = useState(() => localStorage.getItem('vue') || 'net')
  const [status, setStatus] = useState(null)
  const [version, setVersion] = useState(0)
  const [discret, setDiscretState] = useState(() => { try { return localStorage.getItem('discret') === '1' } catch { return false } })
  setDiscret(discret) // lu par fmtEur pendant ce rendu
  const toggleDiscret = () => setDiscretState((d) => { try { localStorage.setItem('discret', d ? '0' : '1') } catch { /* stockage indisponible */ } return !d })
  const eyeBtn = (
    <button type="button" className="icon-btn" aria-pressed={discret} onClick={toggleDiscret}
      aria-label={discret ? 'Afficher les montants' : 'Masquer les montants'} title={discret ? 'Afficher les montants' : 'Masquer les montants'}>
      {discret ? I.eyeOff : I.eye}
    </button>
  )
  const refreshStatus = useCallback(() => api('/api/status').then(setStatus).catch(() => setStatus(null)), [])
  useEffect(() => { refreshStatus() }, [refreshStatus, version])
  useEffect(() => { try { localStorage.setItem('periode', period); localStorage.setItem('vue', view) } catch { /* stockage indisponible */ } }, [period, view])
  const ctx = { period, setPeriod, view, setView, status, version, bump: () => setVersion((v) => v + 1) }
  return (
    <AppCtx.Provider value={ctx}>
      <div className="app">
        <aside className="sidebar">
          <div className="brand">
            <span className="brand-mark"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M4 16l5-6 4 3 7-8"/></svg></span>
            <span>Mon patrimoine</span>
            <span style={{ marginLeft: 'auto' }}>{eyeBtn}</span>
          </div>
          <nav className="nav">
            <NavLink to="/" end>{I.synth}<span>Synthèse</span></NavLink>
            <NavLink to="/patrimoine">{I.patri}<span>Patrimoine</span></NavLink>
            <NavLink to="/budget">{I.budget}<span>Budget</span></NavLink>
            <NavLink to="/objectifs">{I.goal}<span>Objectifs</span></NavLink>
            <NavLink to="/analyse">{I.analyse}<span>Analyse</span></NavLink>
            <NavLink to="/import">{I.import}<span className="lbl-long">Import Excel</span><span className="lbl-short">Import</span></NavLink>
          </nav>
          {DEMO && <div className="alert" style={{ margin: '12px 4px 0', fontSize: 12 }}>Démo en ligne : toutes les données sont fictives.</div>}
          <div className="sidebar-foot">
            {status?.dernier_import
              ? <>Import du {fmtDate(status.dernier_import.date.slice(0, 10))}<br />Cours : {status.cours_mis_a_jour ? fmtDate(status.cours_mis_a_jour.slice(0, 10)) : 'jamais mis à jour'}</>
              : 'Aucun import'}
          </div>
        </aside>
        <main className="main" key={version}>
          <div className="mobile-head">
            <span className="brand-mark"><svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M4 16l5-6 4 3 7-8"/></svg></span>
            Mon patrimoine
            {DEMO && <span className="pill flat" style={{ marginLeft: 'auto' }}>Démo fictive</span>}
            <span style={{ marginLeft: DEMO ? 0 : 'auto' }}>{eyeBtn}</span>
          </div>
          <Routes>
            <Route path="/" element={<Synthese />} />
            <Route path="/patrimoine" element={<Patrimoine />} />
            <Route path="/compte/:id" element={<Compte />} />
            <Route path="/budget" element={<Budget />} />
            <Route path="/objectifs" element={<Objectifs />} />
            <Route path="/analyse" element={<Analyse />} />
            <Route path="/import" element={<Import />} />
            <Route path="/bilan" element={<Bilan />} />
            <Route path="/titre/:isin" element={<Titre />} />
          </Routes>
        </main>
      </div>
    </AppCtx.Provider>
  )
}

createRoot(document.getElementById('root')).render(<StrictMode><HashRouter><App /></HashRouter></StrictMode>)
