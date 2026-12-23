import { useState } from 'react'
import { Link } from 'react-router-dom'
import { PERIODS, useApp, fmtPct, fmtSigned, tone, STATUS } from '../lib.js'

export function PeriodChips() {
  const { period, setPeriod } = useApp()
  return (
    <div className="chips" role="group" aria-label="Période">
      {PERIODS.map((p) => (
        <button key={p.id} className={'chip' + (period === p.id ? ' on' : '')} aria-pressed={period === p.id}
          onClick={() => setPeriod(p.id)}>{p.label}</button>
      ))}
    </div>
  )
}

export function Skeleton({ hero }) {
  return (
    <div aria-busy="true" aria-label="Chargement">
      <div className="sk" style={{ width: 150, height: 20 }} />
      <div className="sk" style={{ width: hero ? 260 : 200, height: hero ? 56 : 34, margin: '14px 0 24px' }} />
      <div className="sk" style={{ height: 260 }} /><div className="sk" style={{ height: 160, marginTop: 16 }} />
    </div>
  )
}

export function Delta({ value, pct, dec = 0 }) {
  const t = tone(value ?? pct)
  const arrow = t === 'up' ? '▲' : t === 'down' ? '▼' : ''
  return (
    <span className="row" style={{ gap: 6 }}>
      {value != null && <span className={'pill ' + t}>{arrow} {fmtSigned(value, dec)}</span>}
      {pct != null && <span className={'pill ' + tone(pct)}>{fmtPct(pct)}</span>}
    </span>
  )
}

export function Status({ statut }) {
  const s = STATUS[statut] || STATUS['Sans cible']
  return (
    <span className="status" title={statut}>
      <span className="dot" style={{ background: s.color }} />
      <span aria-hidden="true" style={{ color: s.color }}>{s.icon}</span>
      {statut}
    </span>
  )
}

export function Ticks({ pct, n = 48 }) {
  const on = Math.round(Math.max(0, Math.min(100, pct || 0)) / 100 * n)
  return (
    <div className="ticks" role="progressbar" aria-valuenow={Math.round(pct || 0)} aria-valuemin={0} aria-valuemax={100}>
      {Array.from({ length: n }, (_, i) => <span key={i} className={i < on ? 'on' : ''} />)}
    </div>
  )
}

export function IconDot({ label, color }) {
  return (
    <span className="icon-dot" style={{ background: color + '33', boxShadow: `inset 0 0 0 1.5px ${color}` }} aria-hidden="true">
      {(label || '?').slice(0, 1).toUpperCase()}
    </span>
  )
}

export function Empty({ title = 'Aucune donnée', children }) {
  return (
    <div className="card empty">
      <h2>{title}</h2>
      <p className="muted">{children || <>Relie ta banque, ou importe ton fichier Excel.</>}</p>
      <div className="row" style={{ justifyContent: 'center', flexWrap: 'wrap' }}>
        <Link to="/banque" className="btn primary">Relier ma banque</Link>
        <Link to="/import" className="btn">Importer mon Excel</Link>
      </div>
    </div>
  )
}

export function ErrorBox({ error }) {
  if (!error) return null
  return <div className="alert err" role="alert">{error.message}</div>
}

// Section repliée : son contenu n'est chargé qu'à l'ouverture
export function Repli({ titre, texte, children }) {
  const [open, setOpen] = useState(false) // le contenu n'est chargé qu'à l'ouverture
  return (
    <section className="card">
      <button className="fold" aria-expanded={open} onClick={() => setOpen(!open)}><span className="grow"><b>{titre}</b><small>{texte}</small></span><span aria-hidden="true">{open ? '−' : '+'}</span></button>
      {open && <div style={{ marginTop: 14 }}>{children}</div>}
    </section>
  )
}
