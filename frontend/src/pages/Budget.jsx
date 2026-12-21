import { useState } from 'react'
import { useApi, useApp, fmtEur, fmtPct, fmtDate, fmtMonth, colorOf } from '../lib.js'
import { Empty, ErrorBox } from '../components/ui.jsx'
import { BudgetSankey, Donut, TrendBars } from '../components/charts.jsx'

export default function Budget() {
  const { status } = useApp()
  const [mois, setMois] = useState(null)
  const { data: b, error, loading } = useApi(`/api/budget${mois ? `?mois=${mois}` : ''}`)
  const [cat, setCat] = useState(null)
  if (status && !status.donnees) return <><div className="topbar"><h1>Budget</h1></div><Empty /></>
  if (b?.vide) return (
    <>
      <div className="topbar"><h1>Budget</h1></div>
      <div className="card empty">
        <h2>Aucun mouvement bancaire</h2>
        <p className="muted">Colle les mouvements de ton compte courant dans l'onglet <strong>Mouvements</strong> de l'Excel (date, compte, libellé, montant négatif pour une dépense), puis ajoute des mots-clés dans l'onglet <strong>Règles</strong> pour les classer.</p>
      </div>
    </>
  )
  const months = b?.mois_disponibles || []
  const idx = months.indexOf(b?.mois)
  const go = (d) => { const m = months[idx + d]; if (m) { setMois(m); setCat(null) } }
  const tx = (b?.transactions || []).filter((t) => !cat || t.categorie === cat)
  return (
    <>
      <div className="topbar">
        <h1>Budget</h1>
        {b && (
          <div className="month-nav" role="group" aria-label="Mois">
            <button className="btn" onClick={() => go(-1)} disabled={idx <= 0} aria-label="Mois précédent">‹</button>
            <select className="select" value={b.mois} onChange={(e) => { setMois(e.target.value); setCat(null) }} aria-label="Choisir le mois">
              {[...months].reverse().map((m) => <option key={m} value={m}>{fmtDate(m + '-01', { month: 'long', year: 'numeric' })}</option>)}
            </select>
            <button className="btn" onClick={() => go(1)} disabled={idx >= months.length - 1} aria-label="Mois suivant">›</button>
          </div>
        )}
      </div>
      <ErrorBox error={error} />
      {b && (
        <div className={'stack' + (loading ? ' loading' : '')}>
          <section className="card">
            <div className="kpis">
              <div className="kpi"><div className="muted small">Revenus</div><div className="v num" style={{ color: 'var(--up)' }}>{fmtEur(b.revenus)}</div></div>
              <div className="kpi"><div className="muted small">Dépenses</div><div className="v num">{fmtEur(b.depenses)}</div></div>
              <div className="kpi"><div className="muted small">Restant</div><div className="v num" style={{ color: b.restant < 0 ? 'var(--down)' : undefined }}>{fmtEur(b.restant)}</div><div className="muted small">revenus − dépenses</div></div>
              <div className="kpi"><div className="muted small">Épargné</div><div className="v num">{fmtEur(b.epargne)}</div><div className="muted small">{b.taux_epargne != null ? `${fmtPct(b.taux_epargne, false)} des revenus` : ''}</div></div>
            </div>
            {b.a_categoriser > 0 && <div className="alert" style={{ marginTop: 12 }}>{b.a_categoriser} mouvement{b.a_categoriser > 1 ? 's' : ''} à catégoriser : ajoute un mot-clé dans l'onglet Règles de l'Excel.</div>}
          </section>

          <div className="grid2">
            <section className="card">
              <h2>Dépenses par catégorie</h2>
              <Donut rows={b.categories} kind="budget" size={140} vertical />
              <div className="row" style={{ marginTop: 10 }}>
                {b.categories.map((c) => (
                  <button key={c.nom} className={'chip' + (cat === c.nom ? ' on' : '')} aria-pressed={cat === c.nom} onClick={() => setCat(cat === c.nom ? null : c.nom)}>{c.nom}</button>
                ))}
              </div>
            </section>
            <section className="card">
              <div className="card-title"><h2>Abonnements détectés</h2><span className="muted small">{fmtEur(b.abonnements_total, 2)} par mois</span></div>
              {b.abonnements.length ? b.abonnements.map((a) => (
                <div key={a.nom} className="spread" style={{ padding: '8px 0', borderBottom: '1px solid var(--border)' }}>
                  <span className="row" style={{ flexWrap: 'nowrap', minWidth: 0 }}>
                    <i style={{ width: 10, height: 10, borderRadius: 2, background: colorOf('budget', a.categorie), flex: 'none' }} />
                    <span style={{ minWidth: 0 }}><div style={{ fontWeight: 600 }}>{a.nom}</div><div className="muted small">{a.categorie} · prochain le {fmtDate(a.prochain)}</div></span>
                  </span>
                  <span className="num" style={{ fontWeight: 600, whiteSpace: 'nowrap' }}>{fmtEur(a.montant_mensuel, 2)}</span>
                </div>
              )) : <div className="muted small">Aucun prélèvement récurrent repéré (même libellé, montant stable, environ un mois d'écart, au moins 3 fois).</div>}
            </section>
          </div>

          <section className="card">
            <div className="card-title"><h2>Flux du mois</h2><span className="muted small">d'où vient l'argent et où il va</span></div>
            <BudgetSankey data={b.flux} />
          </section>

          <section className="card">
            <h2>Sur 12 mois</h2>
            <TrendBars data={b.tendance} />
          </section>

          <section className="card table-wrap">
            <div className="card-title"><h2>Mouvements de {fmtMonth(b.mois + '-01')}</h2>{cat && <button className="chip on" onClick={() => setCat(null)}>{cat} ✕</button>}</div>
            <table className="data">
              <thead><tr><th>Date</th><th>Libellé</th><th className="hide-sm">Catégorie</th><th className="r">Montant</th></tr></thead>
              <tbody>{tx.map((t, i) => (
                <tr key={i}>
                  <td className="num">{fmtDate(t.date, { day: '2-digit', month: '2-digit' })}</td>
                  <td><div>{t.libelle}</div><div className="muted small sm-only">{t.categorie}{t.sous_categorie ? ` · ${t.sous_categorie}` : ''}</div></td>
                  <td className="hide-sm"><span className="level"><i style={{ background: colorOf('budget', t.categorie) }} />{t.categorie}</span></td>
                  <td className="r" style={{ color: t.montant > 0 ? 'var(--up)' : undefined, fontWeight: 600 }}>{t.montant > 0 ? '+' : ''}{fmtEur(t.montant, 2)}</td>
                </tr>))}
              </tbody>
            </table>
          </section>
        </div>
      )}
    </>
  )
}
