import { createContext, useContext, useEffect, useState, useCallback } from 'react'

// ---------- API
// Démo GitHub Pages (VITE_DEMO=1) : pas de serveur, on lit des réponses figées.
export const DEMO = import.meta.env.VITE_DEMO === '1'
export const BASE = import.meta.env.BASE_URL || '/'

// Curseurs : dans la démo en ligne, il n'y a pas de serveur pour recalculer ;
// les résultats sont calculés à l'avance pour ces paliers (même grille que tools/export_demo.py).
export const SLIDERS = DEMO
  ? { epargne: [0, 3000, 100], place: [0, 3000, 100], rendement: [2, 9, 1], reequilibrage: [0, 3000, 100] }
  : { epargne: [0, 4000, 25], place: [0, 4000, 25], rendement: [0, 10, 0.5], reequilibrage: [0, 5000, 50] }

function demoFile(path) {
  const [p, q = ''] = path.split('?')
  const params = [...new URLSearchParams(q).entries()].sort(([a], [b]) => a.localeCompare(b))
  return `${BASE}demo-api/${p.replace(/^\/api\//, '').replaceAll('/', '__')}${params.map(([k, v]) => `__${k}-${v}`).join('')}.json`
}

export async function api(path, opts = {}) {
  if (DEMO) {
    if (opts.method && opts.method !== 'GET') throw new Error('Désactivé dans la démo en ligne : installe l\'app sur ton PC pour importer tes données.')
    path = demoFile(path)
  }
  let res
  try {
    res = await fetch(path, opts)
  } catch {
    // aucune réponse : l'app n'est pas lancée, ou le PC est éteint / hors du tailnet
    const e = new Error(DEMO ? 'La démo ne répond pas : vérifie ta connexion.' : 'Le serveur local ne répond pas : vérifie que Braquet est lancé sur ton PC.')
    e.reseau = true
    throw e
  }
  if (!res.ok) {
    let msg = null
    try { msg = (await res.json()).detail } catch { /* réponse non JSON */ }
    if (!msg && DEMO && res.status === 404) msg = 'Cette page de démo est introuvable ici. La démo a déménagé sur eliottguls.github.io/braquet : ouvre cette adresse (et réinstalle l\'icône si tu l\'avais ajoutée à l\'écran d\'accueil).'
    throw new Error(msg || `Le serveur a répondu « erreur ${res.status} ».`)
  }
  return res.json()
}

export function useApi(path, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true })
  const load = useCallback(() => {
    let alive = true
    setState((s) => ({ ...s, loading: true }))
    api(path)
      .then((data) => alive && setState({ data, error: null, loading: false }))
      .catch((error) => alive && setState((s) => ({ data: s.data, error, loading: false })))
    return () => { alive = false }
  }, [path])
  useEffect(load, [load, ...deps])
  return { ...state, reload: load }
}

// ---------- période et rafraîchissement globaux
export const AppCtx = createContext(null)
export const useApp = () => useContext(AppCtx)

export const PERIODS = [
  { id: '7J', label: '7 j', long: 'sur 7 jours' },
  { id: '1M', label: '1 mois', long: 'sur 1 mois' },
  { id: 'YTD', label: 'Année', long: 'depuis le 1er janvier' },
  { id: '1A', label: '1 an', long: 'sur 1 an' },
  { id: 'TOUT', label: 'Tout', long: 'depuis le début' },
]
export const periodLong = (id) => PERIODS.find((p) => p.id === id)?.long || ''

// ---------- formats
const eur0 = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 })
const eur2 = new Intl.NumberFormat('fr-FR', { style: 'currency', currency: 'EUR', minimumFractionDigits: 2, maximumFractionDigits: 2 })
const num = new Intl.NumberFormat('fr-FR', { maximumFractionDigits: 4 })

// ---------- mode discret : les montants en euros sont masqués, les pourcentages restent visibles
const HIDDEN = '•••\u202f€'
let discret = false
export const setDiscret = (v) => { discret = !!v }
export const isDiscret = () => discret

export const fmtEur = (v, dec = 0) => (v == null ? '—' : discret ? HIDDEN : (dec ? eur2 : eur0).format(v))
export const fmtNum = (v) => (v == null ? '—' : num.format(v))
export const fmtSigned = (v, dec = 0) => (v == null ? '—' : discret ? HIDDEN : `${v > 0 ? '+' : v < 0 ? '−' : ''}${(dec ? eur2 : eur0).format(Math.abs(v))}`)
export const fmtPct = (v, signed = true) =>
  v == null ? '—' : `${signed && v > 0 ? '+' : v < 0 ? '−' : ''}${Math.abs(v).toLocaleString('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}\u202f%`
export const fmtDate = (iso, opts = { day: '2-digit', month: '2-digit', year: 'numeric' }) =>
  iso ? new Date(iso + 'T00:00:00').toLocaleDateString('fr-FR', opts) : '—'
export const fmtMonth = (iso) => fmtDate(iso, { month: 'short', year: 'numeric' })
// l'utilisateur a demandé moins de mouvement à son appareil
export const calme = () => typeof window === 'undefined' || window.matchMedia('(prefers-reduced-motion: reduce)').matches
export const tone = (v) => (v == null || Math.abs(v) < 0.005 ? 'flat' : v > 0 ? 'up' : 'down')

export function untilLabel(iso) {
  if (!iso) return null
  const d = new Date(iso + 'T00:00:00'), now = new Date()
  let m = (d.getFullYear() - now.getFullYear()) * 12 + d.getMonth() - now.getMonth()
  if (m <= 0) return 'Échéance passée'
  const y = Math.floor(m / 12); m %= 12
  return 'Dans ' + [y ? `${y} an${y > 1 ? 's' : ''}` : '', m ? `${m} mois` : ''].filter(Boolean).join(' et ')
}

// ---------- couleurs : chaque entité garde sa couleur, quel que soit son rang
export const SERIES = ['#7f9bfa', '#f0946c', '#5cc9b5', '#e8b94f', '#e79ad6', '#7ccf86', '#ab98f2', '#ea6f7c']
const CLASS_COLORS = {
  Actions: SERIES[0], Livrets: SERIES[1], 'Liquidités': SERIES[2], 'Fonds euros': SERIES[3],
  Crypto: SERIES[4], Immobilier: SERIES[5], Obligations: SERIES[6], 'Monétaire': SERIES[7],
  Or: '#a8946a', 'Non détaillé': '#6f6f6f', Autres: '#565656',
}
export const ACCENT = '#f1c086'

const POCHE_COLORS = { 'Sécurité': SERIES[2], Voiture: SERIES[1], Maison: SERIES[0], Retraite: SERIES[6], Plaisir: SERIES[4] }
const CAT_COLORS = {
  'Comptes bancaires': '#7f9bfa', Livrets: '#5cc9b5', "Comptes d'investissement": '#f1c086', 'Assurance-vie': '#e79ad6',
  'Épargne retraite et salariale': '#ab98f2', Crypto: SERIES[4], Immobilier: '#7ccf86', 'Crédits': '#ea6f7c', Autres: '#6f6f6f',
}
const BUDGET_COLORS = {
  Logement: SERIES[0], Alimentation: SERIES[1], Transport: SERIES[2], Loisirs: SERIES[4], Sport: SERIES[5],
  Abonnements: SERIES[6], 'Santé': SERIES[7], Revenus: SERIES[5], 'Épargne': SERIES[3], Reste: '#6f6f6f', 'À catégoriser': '#565656',
}
// Catégorie inconnue : couleur tirée du nom, donc stable quel que soit son rang
const hashColor = (name) => SERIES[[...String(name)].reduce((h, c) => (h * 31 + c.charCodeAt(0)) >>> 0, 7) % SERIES.length]
export const colorOf = (kind, name, app) => {
  if (kind === 'poche' && String(name).startsWith('projet-')) return app?.couleur != null ? SERIES[app.couleur % SERIES.length] : hashColor(name)
  if (kind === 'budget') return BUDGET_COLORS[name] || hashColor(name)
  return ({ classe: CLASS_COLORS, poche: POCHE_COLORS, categorie: CAT_COLORS }[kind]?.[name]) || '#6f6f6f'
}

export const STATUS = {
  Atteint: { color: '#4fc38a', icon: '✓' },
  'Dans les temps': { color: '#4fc38a', icon: '↗' },
  'En cours': { color: '#7f9bfa', icon: '•' },
  'En retard': { color: '#fbb315', icon: '!' },
  'Sans cible': { color: '#a2a3ab', icon: '–' },
}
