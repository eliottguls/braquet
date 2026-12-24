import { useId, useMemo } from 'react'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ComposedChart, Line, LineChart, Pie, PieChart,
  ResponsiveContainer, Sankey, Tooltip, XAxis, YAxis, ReferenceLine, ReferenceDot,
} from 'recharts'
import { fmtDate, fmtEur, fmtMonth, fmtPct, colorOf, isDiscret, calme, ACCENT } from '../lib.js'

// mêmes valeurs que les jetons de styles.css ; ACCENT (pêche) = la série « moi »
const AXIS = '#3a3b42', GRID = 'var(--grid)', TEXT2 = '#a2a3ab', TEXT = '#f4f4f5', UP = '#4fc38a', DOWN = '#f27d7d', BLEU = '#7f9bfa', ORANGE = '#f0946c', VERT = '#7ccf86', JAUNE = '#e8b94f', VIOLET = '#ab98f2', FOND = '#0f1012'
// tracé de gauche à droite à l'ouverture, puis passage fluide d'une période à l'autre ;
// plus court quand un curseur redessine la courbe en direct
const anim = (ms = 700) => ({ isAnimationActive: !calme(), animationDuration: ms, animationEasing: 'ease-out' })
const tick = { fill: TEXT2, fontSize: 12 }
const kEur = (v) => isDiscret() ? '•••' : Math.abs(v) >= 1000 ? `${(v / 1000).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} k€` : `${Math.round(v)} €`

function Tip({ active, payload, label, rows }) {
  if (!active || !payload?.length) return null
  return (
    <div className="tooltip">
      {rows(payload, label).map((r, i) => (
        <div key={i} className="row" style={{ gap: 8, justifyContent: 'space-between' }}>
          {r.color && <i style={{ display: 'inline-block', width: 12, height: 2, background: r.color }} />}
          <span className="v num">{r.value}</span>
          {r.name && <span className="muted">{r.name}</span>}
        </div>
      ))}
      {label && <div className="muted small" style={{ marginTop: 2 }}>{fmtDate(label)}</div>}
    </div>
  )
}

function dateTicks(data) {
  if (!data?.length) return undefined
  const narrow = typeof window !== 'undefined' && window.innerWidth < 768
  const n = Math.min(narrow ? 3 : 6, data.length)
  return Array.from({ length: n }, (_, i) => data[Math.round(i * (data.length - 1) / Math.max(1, n - 1))].d)
}

// 3 repères ronds, à l'intérieur de la courbe
function niceTicks(lo, hi) {
  const raw = (hi - lo || Math.abs(hi) || 1) / 3, p = 10 ** Math.floor(Math.log10(raw))
  const step = [1, 2, 2.5, 5, 10].map((k) => k * p).find((x) => x >= raw)
  const out = []
  for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) out.push(v)
  return out
}

export function EvolutionChart({ data, height = 260, color = ACCENT, inside = false, label = 'Valeur' }) {
  const id = useId()
  if (!data?.length) return <p className="muted">Pas encore d'historique. Il apparaîtra après une première synchronisation.</p>
  const span = (new Date(data.at(-1).d) - new Date(data[0].d)) / 864e5
  const fmtX = (d) => span > 120 ? fmtMonth(d) : fmtDate(d, { day: 'numeric', month: 'short' })
  const vs = data.map((p) => p.v), lo = Math.min(...vs), hi = Math.max(...vs), pad = (hi - lo || Math.abs(hi) || 1) * 0.12
  const sum = `${label} : ${fmtEur(data[0].v)} le ${fmtDate(data[0].d)}, ${fmtEur(data.at(-1).v)} le ${fmtDate(data.at(-1).d)}`
  return (
    <div role="img" aria-label={sum}>
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 8, right: 0, bottom: 0, left: 0 }} accessibilityLayer={false}>
        <defs>
          <linearGradient id={id} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity={0.26} />
            <stop offset="100%" stopColor={color} stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid vertical={false} stroke={GRID} />
        <XAxis dataKey="d" ticks={dateTicks(data)} tickFormatter={fmtX} tick={<EdgeTick n={dateTicks(data)?.length} pad={inside && typeof window !== 'undefined' && window.innerWidth < 768 ? 18 : 0} />} axisLine={false} tickLine={false} interval={0} />
        {inside
          ? <YAxis orientation="left" mirror tick={{ ...tick, dy: -9, dx: typeof window !== 'undefined' && window.innerWidth < 768 ? 10 : -6 }} tickFormatter={kEur} axisLine={false} tickLine={false} ticks={niceTicks(lo, hi)} interval={0} domain={[lo - pad, hi + pad * 1.6]} />
          : <YAxis orientation="right" tick={tick} tickFormatter={kEur} axisLine={false} tickLine={false} width={62} domain={['auto', 'auto']} />}
        <Tooltip cursor={{ stroke: TEXT2, strokeWidth: 1, strokeDasharray: '3 4' }}
          content={<Tip rows={(p) => [{ value: fmtEur(p[0].value) }]} />} />
        <Area type="linear" dataKey="v" stroke={color} strokeWidth={1.75} fill={`url(#${id})`} {...anim()}
          activeDot={{ r: 5, stroke: FOND, strokeWidth: 2.5 }} />
      </AreaChart>
    </ResponsiveContainer>
    </div>
  )
}

// première et dernière dates alignées sur les bords, pour ne pas être coupées
function EdgeTick({ x, y, payload, index, n, pad = 0, tickFormatter }) {
  return <text x={x + (index === 0 ? pad : index === n - 1 ? -pad : 0)} y={y + 12} fill={TEXT2} fontSize={12} textAnchor={index === 0 ? 'start' : index === n - 1 ? 'end' : 'middle'}>{tickFormatter(payload.value)}</text>
}

export function Sparkline({ data, width = 100, height = 32, plain = false }) {
  if (!data || data.length < 2) return <svg width={width} height={height} />
  const vs = data.map((p) => p.v ?? 0)
  const min = Math.min(...vs), max = Math.max(...vs)
  const up = vs.at(-1) >= vs[0]
  const pts = vs.map((v, i) => `${(i / (vs.length - 1)) * width},${height - 3 - ((v - min) / (max - min || 1)) * (height - 6)}`).join(' ')
  return (
    <svg width={width} height={height} aria-hidden="true">
      <polyline className="trace" pathLength="1" points={pts} fill="none" stroke={plain ? TEXT2 : up ? UP : DOWN} strokeWidth="1.5" strokeLinejoin="round" />
    </svg>
  )
}

export function Donut({ rows, kind, size = 170, center, vertical = false }) {
  const data = useMemo(() => (rows || []).filter((r) => (r.valeur || 0) > 0), [JSON.stringify(rows)])
  if (!data.length) return <div className="muted small">Rien à répartir.</div>
  return (
    <div className="row donut-row" style={{ gap: 20, alignItems: 'center', flexWrap: vertical ? 'wrap' : 'nowrap', justifyContent: vertical ? 'center' : undefined }}>
      <div style={{ width: size, height: size, position: 'relative', flex: 'none' }}>
        <ResponsiveContainer>
          <PieChart>
            <Pie data={data} dataKey="valeur" nameKey="nom" innerRadius="82%" outerRadius="100%" paddingAngle={data.length > 1 ? 2 : 0} cornerRadius={2} stroke="none"
              {...anim()} startAngle={90} endAngle={-270}>
              {data.map((r) => <Cell key={r.nom} fill={colorOf(kind, r.nom)} />)}
            </Pie>
            <Tooltip content={<Tip rows={(p) => [{ value: fmtEur(p[0].value), name: `${p[0].name} · ${p[0].payload.part?.toLocaleString('fr-FR')} %` }]} />} />
          </PieChart>
        </ResponsiveContainer>
        {center && <div style={{ position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', pointerEvents: 'none', textAlign: 'center' }}>{center}</div>}
      </div>
      <table className="data" style={{ flex: 1, minWidth: vertical ? '100%' : 0 }}>
        <tbody>
          {data.map((r) => (
            <tr key={r.nom}>
              <td><i style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 2, background: colorOf(kind, r.nom), marginRight: 8 }} />{r.nom}</td>
              <td className="r">{fmtEur(r.valeur)}</td>
              <td className="r muted">{r.part?.toLocaleString('fr-FR')} %</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function CompareChart({ data, indexName, height = 240 }) {
  if (indexName === 'CW8.PA') indexName = 'ETF Monde'
  if (!data?.length) return <div className="muted small">Pas assez d'historique pour comparer.</div>
  const hasIdx = data.some((r) => r.indice != null)
  return (
    <>
      <div className="legend" style={{ marginBottom: 8 }}>
        <span><i style={{ background: ACCENT }} />Mon portefeuille</span>
        {hasIdx && <span><i style={{ background: BLEU }} />{indexName || 'Indice'}</span>}
        <span className="muted">les deux partent de 100</span>
      </div>
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="d" ticks={dateTicks(data)} tickFormatter={fmtMonth} tick={tick} axisLine={{ stroke: AXIS }} tickLine={false} />
          <YAxis orientation="right" tick={tick} axisLine={false} tickLine={false} width={44} domain={['auto', 'auto']} />
          <ReferenceLine y={100} stroke={AXIS} />
          <Tooltip cursor={{ stroke: TEXT2, strokeWidth: 1 }} content={<Tip rows={(p) => p.map((x) => ({
            color: x.stroke, value: fmtPct(x.value - 100), name: x.dataKey === 'moi' ? 'Mon portefeuille' : (indexName || 'Indice'),
          }))} />} />
          <Line type="monotone" dataKey="moi" stroke={ACCENT} strokeWidth={2} dot={false} {...anim()} />
          {hasIdx && <Line type="monotone" dataKey="indice" stroke={BLEU} strokeWidth={2} dot={false} {...anim()} />}
        </LineChart>
      </ResponsiveContainer>
    </>
  )
}

export function MonthBars({ data, height = 200, color = ACCENT, faded }) {
  const all = useMemo(() => [...(data || []).map((r) => ({ ...r, proj: false })), ...(faded || []).map((r) => ({ ...r, proj: true }))], [data, faded])
  if (!all.some((r) => r.montant)) return <div className="muted small">Aucun montant sur la période.</div>
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={all} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
        <CartesianGrid vertical={false} stroke={GRID} />
        <XAxis dataKey="mois" tickFormatter={(m) => fmtMonth(m + '-01')} tick={tick} axisLine={{ stroke: AXIS }} tickLine={false} interval="preserveStartEnd" minTickGap={24} />
        <YAxis orientation="right" tick={tick} tickFormatter={kEur} axisLine={false} tickLine={false} width={56} />
        <Tooltip cursor={{ fill: 'rgba(255,255,255,0.04)' }} content={<Tip rows={(p) => [{
          value: fmtEur(p[0].value, 2), name: fmtMonth(p[0].payload.mois + '-01') + (p[0].payload.proj ? ' · projection' : ''),
        }]} />} />
        <Bar dataKey="montant" radius={[4, 4, 0, 0]} {...anim()} maxBarSize={22}>
          {all.map((r, i) => <Cell key={i} fill={color} fillOpacity={r.proj ? 0.35 : 1} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

export function GoalChart({ history, projection, target, height = 220 }) {
  const t = (iso) => new Date(iso + 'T00:00:00').getTime()
  const map = new Map()
  ;(history || []).forEach((p) => map.set(p.d, { x: t(p.d), reel: p.v }))
  ;(projection || []).forEach((p) => map.set(p.d, { ...(map.get(p.d) || { x: t(p.d) }), proj: p.v }))
  const data = [...map.values()].sort((a, b) => a.x - b.x)
  if (!data.length) return null
  const x0 = data[0].x, x1 = data.at(-1).x
  const nt = typeof window !== 'undefined' && window.innerWidth < 768 ? 4 : 6
  const ticks = Array.from({ length: nt }, (_, i) => x0 + (i * (x1 - x0)) / (nt - 1))
  const iso = (ms) => new Date(ms).toISOString().slice(0, 10)
  return (
    <>
      <div className="legend" style={{ marginBottom: 8 }}>
        <span><i style={{ background: ACCENT }} />Réel</span>
        <span><i style={{ background: VIOLET }} />Si tu continues comme prévu</span>
        {target != null && <span><i style={{ background: VERT }} />Cible</span>}
      </div>
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="x" type="number" scale="time" domain={[x0, x1]} ticks={ticks} tickFormatter={(ms) => fmtMonth(iso(ms))}
            tick={tick} axisLine={{ stroke: AXIS }} tickLine={false} />
          <YAxis orientation="right" tick={tick} tickFormatter={kEur} axisLine={false} tickLine={false} width={60} domain={[0, (m) => Math.max(m, (target || 0) * 1.05)]} />
          {target != null && <ReferenceLine y={target} stroke={VERT} strokeDasharray="4 4" />}
          <Tooltip cursor={{ stroke: TEXT2, strokeWidth: 1 }} content={({ active, payload, label }) => (
            <Tip active={active} payload={payload} label={label != null ? iso(label) : null} rows={(p) => p.filter((x) => x.value != null).map((x) => ({
              color: x.stroke, value: fmtEur(x.value), name: x.dataKey === 'reel' ? 'Réel' : 'Projection',
            }))} />)} />
          <Line type="monotone" dataKey="reel" stroke={ACCENT} strokeWidth={2} dot={false} connectNulls {...anim()} />
          <Line type="monotone" dataKey="proj" stroke={VIOLET} strokeWidth={2} strokeDasharray="5 4" dot={false} connectNulls {...anim()} />
        </LineChart>
      </ResponsiveContainer>
    </>
  )
}

export function FeesChart({ data, height = 220 }) {
  if (!data?.length) return null
  const ticks = data.filter((p) => p.annee % 5 === 0).map((p) => p.annee)
  return (
    <>
      <div className="legend" style={{ marginBottom: 8 }}>
        <span><i style={{ background: ACCENT }} />Sans frais</span>
        <span><i style={{ background: ORANGE }} />Avec tes frais actuels</span>
      </div>
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="annee" ticks={ticks} tickFormatter={(y) => (y ? `+${y} ans` : 'Auj.')} tick={tick} axisLine={{ stroke: AXIS }} tickLine={false} />
          <YAxis orientation="right" tick={tick} tickFormatter={kEur} axisLine={false} tickLine={false} width={60} />
          <Tooltip cursor={{ stroke: TEXT2, strokeWidth: 1 }} content={({ active, payload }) => (
            <Tip active={active} payload={payload} rows={(p) => [
              ...p.map((x) => ({ color: x.stroke, value: fmtEur(x.value), name: x.dataKey === 'sans_frais' ? 'Sans frais' : 'Avec tes frais' })),
              { value: fmtEur((p[0]?.payload.sans_frais || 0) - (p[0]?.payload.avec_frais || 0)), name: `de frais cumulés, dans ${p[0]?.payload.annee} ans` },
            ]} />)} />
          <Line type="monotone" dataKey="sans_frais" stroke={ACCENT} strokeWidth={2} dot={false} {...anim()} />
          <Line type="monotone" dataKey="avec_frais" stroke={ORANGE} strokeWidth={2} dot={false} {...anim()} />
        </LineChart>
      </ResponsiveContainer>
    </>
  )
}

export function BarList({ rows }) {
  if (!rows?.length) return <div className="muted small">Rien à afficher.</div>
  return (
    <div className="barlist">
      {rows.map((r) => (
        <div key={r.nom} className="barlist-row" title={r.valeur != null ? `${r.nom} : ${fmtEur(r.valeur)}` : undefined}>
          <div className="spread small"><span>{r.nom}</span><span className="num muted">{r.part?.toLocaleString('fr-FR')} %</span></div>
          <div className="barlist-track"><div className="barlist-fill" style={{ width: `${Math.max(1, r.part || 0)}%` }} /></div>
        </div>
      ))}
    </div>
  )
}

export function TrendBars({ data, height = 220 }) {
  if (!data?.length) return null
  return (
    <>
      <div className="legend" style={{ marginBottom: 8 }}>
        <span><i className="box" style={{ background: VERT }} />Revenus</span>
        <span><i className="box" style={{ background: ORANGE }} />Dépenses</span>
        <span><i className="box" style={{ background: JAUNE }} />Épargne</span>
      </div>
      <ResponsiveContainer width="100%" height={height}>
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }} barGap={2}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="mois" tickFormatter={(m) => fmtMonth(m + '-01')} tick={tick} axisLine={{ stroke: AXIS }} tickLine={false} interval="preserveStartEnd" minTickGap={20} />
          <YAxis orientation="right" tick={tick} tickFormatter={kEur} axisLine={false} tickLine={false} width={56} />
          <Tooltip cursor={{ fill: 'rgba(255,255,255,0.04)' }} content={({ active, payload }) => (
            <Tip active={active} payload={payload} rows={(p) => [
              ...p.map((x) => ({ color: x.fill, value: fmtEur(x.value), name: { revenus: 'Revenus', depenses: 'Dépenses', epargne: 'Épargne' }[x.dataKey] })),
              { name: fmtMonth(p[0].payload.mois + '-01') }]} />)} />
          <Bar dataKey="revenus" fill={VERT} radius={[4, 4, 0, 0]} maxBarSize={14} {...anim()} />
          <Bar dataKey="depenses" fill={ORANGE} radius={[4, 4, 0, 0]} maxBarSize={14} {...anim()} />
          <Bar dataKey="epargne" fill={JAUNE} radius={[4, 4, 0, 0]} maxBarSize={14} {...anim()} />
        </BarChart>
      </ResponsiveContainer>
    </>
  )
}

function SankeyNode({ x, y, width, height, payload, containerWidth }) {
  const name = payload.name
  const color = name === 'Budget du mois' ? TEXT2 : payload.depth === 0 ? VERT : colorOf('budget', name)
  const right = x + width + 6 < containerWidth - 80
  // sur téléphone, le nom et le montant passent sur deux lignes pour tenir entre deux colonnes
  const narrow = containerWidth < 560
  const label = narrow && name === 'Budget du mois' ? 'Budget' : name
  const lx = right ? x + width + 6 : x - 6
  const cy = y + height / 2
  return (
    <g>
      <rect x={x} y={y} width={width} height={Math.max(2, height)} rx={2} fill={color} />
      {height > 9 && (narrow && payload.depth < 2 ? (
        <text x={lx} y={cy - 3} textAnchor={right ? 'start' : 'end'} fontSize={11.5} fill={TEXT}>
          {label}<tspan x={lx} dy={15} fill={TEXT2}>{fmtEur(payload.value)}</tspan>
        </text>
      ) : (
        <text x={lx} y={cy + 4} textAnchor={right ? 'start' : 'end'} fontSize={11.5} fill={TEXT}>
          {label} <tspan fill={TEXT2}>{fmtEur(payload.value)}</tspan>
        </text>
      ))}
    </g>
  )
}

export function BudgetSankey({ data, height = 340 }) {
  if (!data?.links?.length) return <div className="muted small">Pas de flux ce mois-ci.</div>
  return (
    <ResponsiveContainer width="100%" height={height}>
      <SankeyInner data={data} />
    </ResponsiveContainer>
  )
}

// ResponsiveContainer passe la largeur mesurée : les étiquettes s'adaptent à l'écran
function SankeyInner({ data, width = 800, height = 340 }) {
  const narrow = width < 560
  return (
    <Sankey width={width} height={height} data={data} nodePadding={14} nodeWidth={8} iterations={32}
      margin={{ top: 8, right: narrow ? 122 : 130, bottom: 8, left: 8 }}
      link={{ stroke: ACCENT, strokeOpacity: 0.16 }} node={(props) => <SankeyNode {...props} containerWidth={width} />}>
      <Tooltip content={({ active, payload }) => active && payload?.[0] ? (
        <div className="tooltip"><span className="v num">{fmtEur(payload[0].value)}</span> <span className="muted">{payload[0].name}</span></div>) : null} />
    </Sankey>
  )
}

export function FanChart({ data, target, height = 260 }) {
  const cle = JSON.stringify(data)
  const rows = useMemo(() => (data || []).map((d) => ({ ...d, band: [d.p10, d.p90] })), [cle])
  if (!rows.length) return null
  // échelle centrée sur la cible et le scénario médian : le haut de l'éventail peut sortir du cadre
  const maxMed = Math.max(...rows.map((r) => r.p50 || 0))
  const haut = Math.max(maxMed * 1.35, (target || 0) * 1.2, 100)
  const pas = 10 ** Math.floor(Math.log10(haut)) / 2
  const top = Math.ceil(haut / pas) * pas
  const an = rows.length > 21 ? 10 : rows.length > 11 ? 5 : 2
  const ticks = rows.filter((r) => r.annee % an === 0).map((r) => r.annee)
  return (
    <>
      <div className="legend" style={{ marginBottom: 8 }}>
        <span><i style={{ background: ACCENT }} />Au milieu</span>
        <span><i className="box" style={{ background: 'rgba(241,192,134,0.3)' }} />8 cas sur 10</span>
        {rows[0].verse != null && <span><i style={{ background: TEXT2 }} />Argent mis de côté, sans gain</span>}
        {target != null && <span><i style={{ background: VERT }} />Cible</span>}
        <span className="muted">en euros d'aujourd'hui</span>
      </div>
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="annee" ticks={ticks} tickFormatter={(y) => (y ? `+${y} ans` : 'Auj.')} tick={tick} axisLine={{ stroke: AXIS }} tickLine={false} />
          <YAxis orientation="right" tick={tick} tickFormatter={kEur} axisLine={false} tickLine={false} width={64} domain={[0, top]} allowDataOverflow />
          {target != null && <ReferenceLine y={target} stroke={VERT} strokeDasharray="4 4" />}
          <Tooltip cursor={{ stroke: TEXT2, strokeWidth: 1 }} content={({ active, payload }) => active && payload?.length ? (
            <div className="tooltip">
              <div><span className="v num">{fmtEur(payload[0].payload.p50)}</span> <span className="muted">au milieu</span></div>
              <div className="small muted">entre {fmtEur(payload[0].payload.p10)} et {fmtEur(payload[0].payload.p90)}</div>
              {payload[0].payload.verse != null && <div className="small muted">dont {fmtEur(payload[0].payload.verse)} mis de côté</div>}
              <div className="small muted">dans {payload[0].payload.annee} ans</div>
            </div>) : null} />
          <Area dataKey="band" stroke="none" fill={ACCENT} fillOpacity={0.18} {...anim(300)} />
          {rows[0].verse != null && <Line dataKey="verse" stroke={TEXT2} strokeWidth={1.5} strokeDasharray="4 4" dot={false} {...anim(300)} />}
          <Line dataKey="p50" stroke={ACCENT} strokeWidth={2} dot={false} {...anim(300)} />
        </ComposedChart>
      </ResponsiveContainer>
    </>
  )
}

// Cours d'un titre, prix de revient moyen en pointillés, achats (vert) et ventes (rouge) au prix payé
export function PriceChart({ data, ops = [], height = 260 }) {
  if (!data?.length) return <div className="muted small" style={{ height: 80 }}>Pas de cours pour ce titre : ajoute son ticker dans l'onglet Supports.</div>
  const span = (new Date(data.at(-1).d) - new Date(data[0].d)) / 864e5
  const fmtX = (d) => span > 120 ? fmtMonth(d) : fmtDate(d, { day: '2-digit', month: 'short' })
  const first = data[0].d
  const dots = ops.filter((o) => (o.type === 'achat' || o.type === 'vente') && o.prix_unitaire != null && o.date >= first)
    .map((o) => ({ ...o, x: (data.find((p) => p.d >= o.date) || data.at(-1)).d }))
  const hasPru = data.some((p) => p.pru != null)
  return (
    <>
      <div className="legend" style={{ marginBottom: 8 }}>
        <span><i style={{ background: ACCENT }} />Cours</span>
        {hasPru && <span><i style={{ background: TEXT2 }} />Prix de revient moyen</span>}
        {dots.some((o) => o.type === 'achat') && <span><i className="box" style={{ background: UP, borderRadius: '50%' }} />Achat</span>}
        {dots.some((o) => o.type === 'vente') && <span><i className="box" style={{ background: DOWN, borderRadius: '50%' }} />Vente</span>}
      </div>
      <ResponsiveContainer width="100%" height={height}>
        <ComposedChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke={GRID} />
          <XAxis dataKey="d" ticks={dateTicks(data)} tickFormatter={fmtX} tick={tick} axisLine={{ stroke: AXIS }} tickLine={false} />
          <YAxis orientation="right" tick={tick} tickFormatter={(v) => isDiscret() ? '•••' : v.toLocaleString('fr-FR', { maximumFractionDigits: 1 })} axisLine={false} tickLine={false} width={52} domain={['auto', 'auto']} />
          <Tooltip cursor={{ stroke: TEXT2, strokeWidth: 1 }} content={<Tip rows={(p) => p.filter((x) => x.value != null).map((x) => ({
            color: x.stroke, value: fmtEur(x.value, 2), name: x.dataKey === 'cours' ? 'cours' : 'prix de revient moyen',
          }))} />} />
          {hasPru && <Line type="stepAfter" dataKey="pru" stroke={TEXT2} strokeWidth={1.5} strokeDasharray="5 4" dot={false} connectNulls={false} {...anim()} />}
          <Line type="monotone" dataKey="cours" stroke={ACCENT} strokeWidth={2} dot={false} {...anim()} />
          {dots.map((o, i) => <ReferenceDot key={i} x={o.x} y={o.prix_unitaire} r={5} fill={o.type === 'achat' ? UP : DOWN} stroke={FOND} strokeWidth={2} ifOverflow="extendDomain" />)}
        </ComposedChart>
      </ResponsiveContainer>
    </>
  )
}
