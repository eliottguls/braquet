import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useApi, useApp, fmtEur, fmtPct, fmtDate, untilLabel, colorOf, DEMO, SLIDERS } from '../lib.js'
import { Empty, ErrorBox, Status, Ticks, IconDot } from '../components/ui.jsx'
import { GoalChart, FanChart } from '../components/charts.jsx'

export default function Objectifs() {
  const { status } = useApp()
  const { data, error } = useApi('/api/goals')
  const [open, setOpen] = useState(null)
  if (status && !status.donnees) return <><div className="topbar"><h1>Objectifs</h1></div><Empty /></>
  const goals = data?.objectifs || []
  const dated = goals.filter((g) => g.date_cible)
  const y0 = new Date().getFullYear()
  const y1 = Math.max(y0 + 1, ...dated.map((g) => +g.date_cible.slice(0, 4)))
  const pos = (iso) => ((new Date(iso) - new Date(`${y0}-01-01`)) / (new Date(`${y1 + 1}-01-01`) - new Date(`${y0}-01-01`))) * 100
  const years = []
  const step = Math.max(1, Math.ceil((y1 - y0 + 1) / 8))
  for (let y = y0; y <= y1 + 1; y += step) years.push(y)
  return (
    <>
      <div className="topbar"><h1>Objectifs</h1><span className="muted small">Calculés sur la valeur actuelle des comptes de chaque poche</span></div>
      <ErrorBox error={error} />
      {dated.length > 0 && (
        <section className="card" style={{ marginBottom: 16 }}>
          <div className="timeline" aria-label="Frise des objectifs">
            <div className="line" />
            {years.map((y) => <span key={y} className="year" style={{ left: `${pos(`${y}-01-01`)}%` }}>{y}</span>)}
            {dated.map((g) => (
              <span key={g.poche} className="mark" style={{ left: `${pos(g.date_cible)}%` }} title={`${g.nom} : ${fmtDate(g.date_cible)}`}>
                <IconDot label={g.nom} color={colorOf('poche', g.poche)} />
              </span>
            ))}
          </div>
        </section>
      )}
      <div className="grid2">
        {goals.map((g) => (
          <button key={g.poche} className="card" style={{ textAlign: 'left', cursor: 'pointer', borderColor: open === g.poche ? 'var(--accent)' : undefined }}
            aria-expanded={open === g.poche} onClick={() => setOpen(open === g.poche ? null : g.poche)}>
            <div className="spread">
              <span className="row"><IconDot label={g.nom} color={colorOf('poche', g.poche)} />
                <span><strong>{g.nom}</strong><div className="muted small">{g.date_cible ? untilLabel(g.date_cible) : 'Sans date'} · poche {g.poche}</div></span></span>
              <Status statut={g.statut} />
            </div>
            <Ticks pct={g.progression} />
            <div className="spread small"><span className="num">{fmtEur(g.actuel)}</span><span className="muted num">{fmtEur(g.cible)}</span></div>
            {g.mois_couverts != null && <div className="small muted" style={{ marginTop: 6 }}>{g.mois_couverts.toLocaleString('fr-FR')} mois de dépenses couverts sur {g.mois_vises} visés</div>}
          </button>
        ))}
      </div>
      {open && <Detail g={goals.find((x) => x.poche === open)} />}
      <Independance />
    </>
  )
}

function Detail({ g }) {
  if (!g) return null
  const late = g.statut === 'En retard'
  return (
    <section className="card" style={{ marginTop: 16 }}>
      <div className="card-title"><h2>{g.nom}</h2><Status statut={g.statut} /></div>
      <div className="kpis" style={{ marginBottom: 16 }}>
        <div className="kpi"><div className="muted small">Progression</div><div className="v num">{g.progression != null ? `${g.progression.toLocaleString('fr-FR')} %` : '—'}</div></div>
        <div className="kpi"><div className="muted small">Versement prévu</div><div className="v num">{fmtEur(g.versement_prevu)}/mois</div></div>
        <div className="kpi"><div className="muted small">Versement nécessaire</div><div className="v num">{g.versement_necessaire != null ? `${fmtEur(g.versement_necessaire)}/mois` : '—'}</div></div>
        <div className="kpi"><div className="muted small">Rendement visé / nécessaire</div><div className="v num">{fmtPct(g.rendement_vise, false)} / {g.rendement_necessaire == null ? '—' : g.rendement_necessaire <= 0 ? 'aucun' : fmtPct(g.rendement_necessaire, false)}</div></div>
        <div className="kpi"><div className="muted small">Objectif atteint vers</div><div className="v num">{g.date_estimee ? fmtDate(g.date_estimee, { month: 'long', year: 'numeric' }) : '—'}</div></div>
      </div>
      <GoalChart history={g.historique} projection={g.projection} target={g.cible} />
      {late && (
        <div className="alert" style={{ marginTop: 16 }}>
          <strong>Pour revenir dans les temps</strong>, au choix :
          <ul style={{ margin: '6px 0 0', paddingLeft: 18 }}>
            {g.versement_necessaire != null && <li>verser {fmtEur(g.versement_necessaire)} par mois au lieu de {fmtEur(g.versement_prevu)} ;</li>}
            {g.date_estimee && <li>repousser la date cible à {fmtDate(g.date_estimee, { month: 'long', year: 'numeric' })} ;</li>}
            {g.cible_atteignable != null && <li>ramener la cible à {fmtEur(g.cible_atteignable)} ;</li>}
            <li>rattacher un autre compte à la poche {g.poche} dans l'onglet Comptes.</li>
          </ul>
        </div>
      )}
      <div className="grid2" style={{ marginTop: 16 }}>
        <div><h3 className="small muted">Comptes de la poche</h3>
          {g.comptes.length ? g.comptes.map((c) => <div key={c.id} className="spread small" style={{ padding: '4px 0' }}><Link to={`/compte/${encodeURIComponent(c.id)}`}>{c.nom}</Link><span className="num">{fmtEur(c.valeur)}</span></div>)
            : <div className="small muted">Aucun compte rattaché à cette poche.</div>}
        </div>
        <div><h3 className="small muted">Règle de gestion</h3><p className="small" style={{ margin: 0 }}>{g.regle_de_gestion || '—'}</p>
          {g.supports_adaptes && <p className="small muted">Supports adaptés : {g.supports_adaptes}</p>}</div>
      </div>
    </section>
  )
}

export function Range({ id, k, value, onChange }) {
  const [min, max, step] = SLIDERS[k]
  return <input id={id} type="range" min={min} max={max} step={step} value={Math.min(max, Math.max(min, value))} onChange={onChange} />
}

function Independance() {
  const [form, setForm] = useState(null)
  const [query, setQuery] = useState('')
  const { data: sim } = useApi(`/api/simulation${query}`)
  useEffect(() => {
    if (sim && !form) setForm({ versement: sim.versement, rendement: sim.rendement, volatilite: sim.volatilite })
  }, [sim, form])
  useEffect(() => {
    if (!form) return
    const t = setTimeout(() => setQuery(`?versement=${form.versement}&rendement=${form.rendement}&volatilite=${form.volatilite}`), 350)
    return () => clearTimeout(t)
  }, [form])
  if (!sim) return null
  const f = form || sim
  const set = (k) => (e) => setForm({ ...f, [k]: Number(e.target.value) })
  const p = sim.proba_10_20_30
  return (
    <section className="card" style={{ marginTop: 16 }}>
      <div className="card-title"><h2>Indépendance financière</h2><span className="muted small">{sim.scenarios.toLocaleString('fr-FR')} scénarios de marché simulés</span></div>
      <div className="kpis" style={{ marginBottom: 16 }}>
        <div className="kpi"><div className="muted small">Capital visé</div><div className="v num">{sim.cible != null ? fmtEur(sim.cible) : '—'}</div>
          <div className="muted small">{sim.depenses_mensuelles != null ? `${fmtEur(sim.depenses_mensuelles)}/mois de dépenses ÷ ${fmtPct(sim.taux_retrait, false)}` : 'renseigne depenses_mensuelles'}</div></div>
        <div className="kpi"><div className="muted small">Atteint vers</div><div className="v num">{sim.date_mediane || 'au-delà de ' + (new Date().getFullYear() + sim.annees)}</div><div className="muted small">une fois sur deux</div></div>
        <div className="kpi"><div className="muted small">Probabilité</div><div className="v num">{p['20'] != null ? `${Math.round(p['20'])} %` : '—'}</div><div className="muted small">dans 20 ans ({p['10'] != null ? Math.round(p['10']) : '—'} % à 10 ans, {p['30'] != null ? Math.round(p['30']) : '—'} % à 30 ans)</div></div>
        <div className="kpi"><div className="muted small">Capital de départ</div><div className="v num">{fmtEur(sim.capital_depart)}</div><div className="muted small">patrimoine brut hors immobilier</div></div>
      </div>
      <FanChart data={sim.serie} target={sim.cible} />
      <div style={{ marginTop: 16 }}>
        <div className="slider-row"><label htmlFor="s-v" className="small">Versement mensuel</label>
          <Range id="s-v" k="versement" value={f.versement} onChange={set('versement')} /><span className="num small r">{fmtEur(f.versement)}</span></div>
        <div className="slider-row"><label htmlFor="s-r" className="small">Rendement annuel</label>
          <Range id="s-r" k="rendement" value={f.rendement} onChange={set('rendement')} /><span className="num small">{fmtPct(f.rendement, false)}</span></div>
        <div className="slider-row"><label htmlFor="s-s" className="small">Volatilité annuelle</label>
          <Range id="s-s" k="volatilite" value={f.volatilite} onChange={set('volatilite')} /><span className="num small">{fmtPct(f.volatilite, false)}</span></div>
      </div>
      <p className="muted small" style={{ marginBottom: 0 }}>
        Montants en euros d'aujourd'hui (inflation de {fmtPct(sim.inflation, false)} déduite). Une projection n'est pas une garantie.
        {DEMO ? ' Dans la démo en ligne, les curseurs avancent par paliers : les résultats y sont calculés à l\'avance.' : ' Les valeurs par défaut viennent des Objectifs et des Hypothèses de ton Excel.'}
      </p>
    </section>
  )
}
