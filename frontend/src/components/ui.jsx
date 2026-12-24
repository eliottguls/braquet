import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { PERIODS, useApp, fmtEur, isDiscret, calme, fmtPct, fmtSigned, tone, STATUS } from '../lib.js'

// Choix sur une ligne : la pastille glisse vers l'option choisie
export function Choix({ options, value, onChange, label, style }) {
  const i = options.findIndex(([k]) => k === value)
  return (
    <div className={'chips' + (i < 0 ? '' : ' glisse')} role="group" aria-label={label} style={{ ...style, '--n': options.length, '--i': i }}>
      {options.map(([k, l]) => <button key={k} className={'chip' + (k === value ? ' on' : '')} aria-pressed={k === value} onClick={() => onChange(k)}>{l}</button>)}
    </div>
  )
}

export function PeriodChips() {
  const { period, setPeriod } = useApp()
  return <Choix label="Période" options={PERIODS.map((p) => [p.id, p.label])} value={period} onChange={setPeriod} />
}

// Grand montant qui défile jusqu'à sa valeur : depuis zéro la première fois, depuis l'ancienne valeur ensuite.
// `id` retient la dernière valeur vue, pour ne pas rejouer le défilement à chaque retour sur la page.
const vus = new Map()
export function Montant({ id, value, dec = 0, as: Tag = 'span', className }) {
  const ref = useRef(null)
  const actuel = useRef(vus.get(id) ?? 0)
  useLayoutEffect(() => {
    const el = ref.current, de = actuel.current, ms = vus.has(id) ? 450 : 800
    const fin = () => { actuel.current = value; el.textContent = fmtEur(value, dec) }
    vus.set(id, value)
    if (value == null || de == null || de === value || isDiscret() || calme() || document.hidden) return fin()
    let raf, debut
    const pas = (t) => {
      debut ??= t
      const k = Math.min(1, (t - debut) / ms)
      if (k >= 1) return fin()
      actuel.current = de + (value - de) * (1 - (1 - k) ** 4)
      el.textContent = fmtEur(actuel.current, dec)
      raf = requestAnimationFrame(pas)
    }
    el.textContent = fmtEur(de, dec)
    raf = requestAnimationFrame(pas)
    const filet = setTimeout(fin, ms + 400) // page en arrière-plan : le vrai montant s'affiche quand même
    return () => { cancelAnimationFrame(raf); clearTimeout(filet) }
  }, [id, value, dec])
  return <Tag ref={ref} className={className}>{fmtEur(value, dec)}</Tag>
}

// Menu déroulant du titre (patrimoine net, brut, financier)
export function Menu({ options, value, onChange, label }) {
  const [open, setOpen] = useState(false)
  const box = useRef(null)
  const fermer = () => { setOpen(false); box.current?.querySelector('.view-select')?.focus() }
  useEffect(() => {
    if (!open) return
    box.current.querySelector('[aria-checked="true"]')?.focus()
    const dehors = (e) => { if (!box.current?.contains(e.target)) setOpen(false) }
    document.addEventListener('pointerdown', dehors)
    return () => document.removeEventListener('pointerdown', dehors)
  }, [open])
  const touche = (e) => {
    if (!open) return
    if (e.key === 'Escape') return fermer()
    if (e.key === 'Tab') return setOpen(false)
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return
    e.preventDefault()
    const l = [...box.current.querySelectorAll('[role=menuitemradio]')]
    l[(l.indexOf(document.activeElement) + (e.key === 'ArrowDown' ? 1 : -1) + l.length) % l.length].focus()
  }
  return (
    <div className="view-menu" ref={box} onKeyDown={touche}>
      <button className="view-select" aria-haspopup="menu" aria-expanded={open} aria-label={`${label} : ${options[value]}`} onClick={() => setOpen(!open)}>
        {options[value]}<svg viewBox="0 0 12 8" aria-hidden="true"><path d="M1 1l5 5 5-5" fill="none" stroke="currentColor" strokeWidth="1.8" /></svg></button>
      {open && <div className="view-list" role="menu" aria-label={label}>
        {Object.entries(options).map(([k, l]) => <button key={k} role="menuitemradio" aria-checked={k === value} onClick={() => { onChange(k); fermer() }}>{l}{k === value && <span aria-hidden="true">✓</span>}</button>)}
      </div>}
    </div>
  )
}

const TRAITS = {
  'Comptes bancaires': 'M3 7h18v11H3zM3 11h18M16 15h2',
  Livrets: 'M4 12a7 6 0 0 1 7-6h3l3-2v3.5a6 6 0 0 1 2 2.5h2v4h-2.5a7 7 0 0 1-2.5 2.5V20h-3v-2h-3v2H7v-3a6 6 0 0 1-3-5zM15.5 11v.01',
  "Comptes d'investissement": 'M3 17l6-6 4 4 8-9M15 6h6v6',
  'Épargne retraite et salariale': 'M12 4v16M4 12a8 8 0 0 1 16 0zM12 20a2.5 2.5 0 0 0 5 0',
  'Assurance-vie': 'M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z',
  Crypto: 'M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 12l8-4.5M12 12v9M12 12L4 7.5',
  Immobilier: 'M3 11l9-7 9 7M5 10v10h14V10M10 20v-6h4v6',
  'Crédits': 'M7 17L17 7M8 7.5v.01M16 16.5v.01',
}
export function CatIcon({ categorie, color }) {
  return <span className="cat-ico" style={{ '--c': color }} aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d={TRAITS[categorie] || 'M12 5v14M5 12h14'} /></svg></span>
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
    <span className="icon-dot" style={{ background: color + '2e', color }} aria-hidden="true">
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
