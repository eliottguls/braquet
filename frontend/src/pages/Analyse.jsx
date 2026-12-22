import { useEffect, useState } from 'react'
import { useApi, useApp, fmtEur, fmtPct, fmtDate, periodLong, colorOf, DEMO } from '../lib.js'
import { Link } from 'react-router-dom'
import { PeriodChips, Empty, ErrorBox } from '../components/ui.jsx'
import { CompareChart, Donut, MonthBars, FeesChart, BarList } from '../components/charts.jsx'

export default function Analyse() {
  const { period, status } = useApp()
  const { data, error, loading } = useApi(`/api/analysis?period=${period}`)
  if (status && !status.donnees) return <><div className="topbar"><h1>Analyse</h1></div><Empty /></>
  const p = data?.portefeuille
  return (
    <>
      <div className="topbar"><h1>Analyse</h1><PeriodChips /></div>
      <ErrorBox error={error} />
      {data && (
        <div className={'stack' + (loading ? ' loading' : '')}>
          <section className="card">
            <div className="card-title"><h2>Performance des placements</h2><span className="muted small">{periodLong(period)}</span></div>
            <div className="kpis" style={{ marginBottom: 16 }}>
              <div className="kpi"><div className="muted small">Performance (TWR)</div><div className="v num">{fmtPct(p.twr)}</div><div className="muted small">versements exclus</div></div>
              <div className="kpi"><div className="muted small">Rendement annuel (TRI)</div><div className="v num">{fmtPct(p.tri)}</div><div className="muted small">selon tes dates de versement</div></div>
              <div className="kpi"><div className="muted small">{p.indice || 'Indice de référence'}</div><div className="v num">{fmtPct(p.indice_perf)}</div><div className="muted small">même période</div></div>
              <div className="kpi"><div className="muted small">Plus-values réalisées</div><div className="v num">{fmtEur(p.plus_values_realisees)}</div><div className="muted small">depuis le début</div></div>
              <div className="kpi"><div className="muted small">Frais payés</div><div className="v num">{fmtEur(p.frais)}</div><div className="muted small">depuis le début</div></div>
            </div>
            <CompareChart data={p.serie} indexName={p.indice} />
          </section>

          <Fees />
          <Taxes />
          <Diversification />

          <section className="card">
            <div className="card-title"><h2>Performance par classe d'actifs</h2><span className="muted small">évolution des cours {periodLong(period)}, pondérée par tes quantités</span></div>
            {data.classes.length ? (
              <table className="data">
                <thead><tr><th>Classe</th><th className="r">Valeur</th><th className="r">Performance</th></tr></thead>
                <tbody>{data.classes.map((c) => (
                  <tr key={c.classe}><td><i style={{ display: 'inline-block', width: 10, height: 10, borderRadius: 2, background: colorOf('classe', c.classe), marginRight: 8 }} />{c.classe}</td>
                    <td className="r">{fmtEur(c.valeur)}</td><td className="r">{fmtPct(c.perf)}</td></tr>))}
                </tbody>
              </table>
            ) : <div className="muted small">Aucune position cotée.</div>}
          </section>

          <div className="grid2">
            <section className="card"><h2>Par classe d'actifs</h2><Donut rows={data.repartition.classes} kind="classe" size={140} /></section>
            <section className="card"><h2>Par poche</h2><Donut rows={data.repartition.poches} kind="poche" size={140} /></section>
          </div>

          <Rebalance />
          <Dividends />

          <section className="card">
            <h2>Versements nets par mois</h2>
            <MonthBars data={data.versements} color="#00a888" />
          </section>
        </div>
      )}
    </>
  )
}

const LEVELS = { 'élevé': ['#dc3c3d', '!'], moyen: ['#fbb315', '~'], faible: ['#0aac23', '✓'] }

function Fees() {
  const { data: f } = useApi('/api/fees')
  if (!f) return null
  if (!f.lignes.length) return (
    <section className="card"><h2>Scanner de frais</h2>
      <p className="muted small" style={{ margin: 0 }}>Renseigne les frais de tes supports (colonne TER_% de l'onglet Supports) et de tes enveloppes (frais_enveloppe_% dans Comptes) pour voir ce qu'ils te coûtent.</p></section>)
  return (
    <section className="card">
      <div className="card-title"><h2>Scanner de frais</h2><span className="muted small">sur {fmtEur(f.capital)} de placements, sans nouveaux versements</span></div>
      <div className="kpis" style={{ marginBottom: 16 }}>
        <div className="kpi"><div className="muted small">Frais par an</div><div className="v num">{fmtEur(f.frais_annuels)}</div><div className="muted small">soit {fmtPct(f.taux_moyen, false)} par an</div></div>
        <div className="kpi"><div className="muted small">Coût sur {f.annees} ans</div><div className="v num">{fmtEur(f.cout_total)}</div><div className="muted small">à {fmtPct(f.rendement_suppose, false)} de rendement par an</div></div>
        {f.repere != null && <div className="kpi"><div className="muted small">Économie possible</div><div className="v num">{fmtEur(f.economie_possible)}</div><div className="muted small">si chaque support coûtait au plus {fmtPct(f.repere, false)}</div></div>}
      </div>
      <FeesChart data={f.projection} />
      <div className="table-wrap" style={{ marginTop: 12 }}>
        <table className="data">
          <thead><tr><th>Support</th><th className="hide-sm">Compte</th><th className="r hide-sm">Valeur</th><th className="r">Frais</th><th className="r">Par an</th><th className="r hide-sm">Sur {f.annees} ans</th><th>Niveau</th></tr></thead>
          <tbody>{f.lignes.map((l, i) => {
            const [c, ic] = LEVELS[l.niveau] || ['#9aa6a8', '•']
            return (
              <tr key={i}>
                <td><div style={{ fontWeight: 600 }}>{l.support}</div><div className="muted small">{l.economie_possible ? `${fmtEur(l.economie_possible)} économisables sur ${f.annees} ans` : l.isin || 'Frais du contrat'}</div></td>
                <td className="hide-sm"><Link to={`/compte/${encodeURIComponent(l.compte_id)}`}>{l.compte}</Link></td>
                <td className="r hide-sm">{fmtEur(l.valeur)}</td>
                <td className="r">{fmtPct(l.taux, false)}</td>
                <td className="r">{fmtEur(l.frais_annuels)}</td>
                <td className="r hide-sm">{fmtEur(l[`cout_${f.annees}_ans`])}</td>
                <td><span className="level"><i style={{ background: c }} /><span aria-hidden="true" style={{ color: c }}>{ic}</span>{l.niveau}</span></td>
              </tr>)
          })}</tbody>
        </table>
      </div>
      <p className="muted small" style={{ marginBottom: 0 }}>Repères de l'app : un support est « élevé » à partir de 0,5 % par an, une enveloppe à partir de 0,6 %.</p>
    </section>
  )
}

function Diversification() {
  const { data: d } = useApi('/api/diversification')
  if (!d || !d.lignes) return null
  return (
    <section className="card">
      <div className="card-title"><h2>Diversification</h2><span className="muted small">placements cotés uniquement, {fmtEur(d.total)}</span></div>
      <div className="kpis" style={{ marginBottom: 16 }}>
        <div className="kpi"><div className="muted small">Lignes</div><div className="v num">{d.lignes}</div></div>
        {d.plus_grosse_ligne && <div className="kpi"><div className="muted small">Plus grosse ligne</div><div className="v num">{d.plus_grosse_ligne.part.toLocaleString('fr-FR')} %</div><div className="muted small">{d.plus_grosse_ligne.nom}</div></div>}
        <div className="kpi"><div className="muted small">Lignes équivalentes</div><div className="v num">{d.lignes_equivalentes?.toLocaleString('fr-FR')}</div><div className="muted small">nombre de lignes de même poids qui donnerait la même concentration</div></div>
      </div>
      <div className="grid3">
        <div><h3 className="small muted">Par zone</h3><BarList rows={d.zones} /></div>
        <div><h3 className="small muted">Par secteur</h3><BarList rows={d.secteurs} /></div>
        <div><h3 className="small muted">Par taille</h3><BarList rows={d.tailles} /></div>
      </div>
      <p className="muted small" style={{ marginBottom: 0 }}>Calculé avec la zone, le secteur et la taille de chaque support (onglet Supports). Un ETF monde compte en entier dans « Monde ».</p>
    </section>
  )
}

function Dividends() {
  const { data: d } = useApi('/api/dividends')
  if (!d) return null
  const has = d.recu_total || d.a_venir_12m
  const past = d.mois.filter((m) => !m.futur).map((m) => ({ mois: m.mois, montant: m.recu }))
  const next = d.mois.filter((m) => m.futur).map((m) => ({ mois: m.mois, montant: m.prevu }))
  return (
    <section className="card">
      <div className="card-title"><h2>Dividendes</h2><span className="muted small">12 derniers mois et 12 prochains</span></div>
      {!has ? <p className="muted small" style={{ margin: 0 }}>Aucun dividende : saisis-les dans Opérations avec le type « dividende » et l'ISIN du titre.</p> : <>
        <div className="kpis" style={{ marginBottom: 16 }}>
          <div className="kpi"><div className="muted small">Reçus sur 12 mois</div><div className="v num">{fmtEur(d.recu_12m)}</div><div className="muted small">{fmtEur(d.recu_total)} depuis le début</div></div>
          <div className="kpi"><div className="muted small">Attendus sur 12 mois</div><div className="v num">{fmtEur(d.a_venir_12m)}</div><div className="muted small">soit {fmtEur(d.par_mois)} par mois</div></div>
          <div className="kpi"><div className="muted small">Rendement</div><div className="v num">{fmtPct(d.rendement_portefeuille, false)}</div><div className="muted small">sur {fmtEur(d.valeur_titres)} de titres</div></div>
        </div>
        <MonthBars data={past} faded={next} />
        <p className="muted small">Barres pâles : dividendes attendus, au même montant par action que l'an dernier, multiplié par ce que tu détiens aujourd'hui.</p>
        <div className="grid2">
          <div className="table-wrap">
            <table className="data">
              <thead><tr><th>Titre</th><th className="r">Reçus 12 mois</th><th className="r">Attendus</th><th className="r">Rendement</th></tr></thead>
              <tbody>{d.titres.map((t) => (
                <tr key={t.isin || t.nom}><td>{t.nom}</td><td className="r">{fmtEur(t.recu_12m)}</td><td className="r">{fmtEur(t.a_venir_12m)}</td>
                  <td className="r">{fmtPct(t.rendement, false)}</td></tr>))}</tbody>
            </table>
          </div>
          <div>
            <h3 className="small muted" style={{ margin: '8px 0' }}>Prochains versements</h3>
            {d.prochains.length ? d.prochains.map((x, i) => (
              <div key={i} className="spread small" style={{ padding: '7px 0', borderBottom: '1px solid var(--border)' }}>
                <span><span className="num">{fmtDate(x.date, { day: '2-digit', month: 'short', year: 'numeric' })}</span> <span className="muted">{x.nom}</span></span>
                <span className="num" style={{ fontWeight: 600 }}>{fmtEur(x.montant, 2)}</span>
              </div>)) : <div className="muted small">Aucun versement attendu.</div>}
          </div>
        </div>
      </>}
    </section>
  )
}

function Taxes() {
  const { data: t } = useApi('/api/taxes')
  if (!t || !t.comptes.length) return null
  return (
    <section className="card">
      <div className="card-title"><h2>Fiscalité latente</h2><span className="muted small">si tu vendais tout aujourd'hui</span></div>
      <div className="kpis" style={{ marginBottom: 16 }}>
        <div className="kpi"><div className="muted small">Impôt estimé</div><div className="v num">{fmtEur(t.impot)}</div><div className="muted small">{t.taux_moyen != null ? `${fmtPct(t.taux_moyen, false)} de la valeur` : ' '}</div></div>
        <div className="kpi"><div className="muted small">Net après impôt</div><div className="v num">{fmtEur(t.net)}</div><div className="muted small">sur {fmtEur(t.valeur)} brut</div></div>
      </div>
      <div className="table-wrap">
        <table className="data">
          <thead><tr><th>Compte</th><th className="hide-sm">Régime</th><th className="r">Plus-value</th><th className="r">Impôt</th></tr></thead>
          <tbody>{t.comptes.map((r) => (
            <tr key={r.id}>
              <td><Link to={`/compte/${encodeURIComponent(r.id)}`} style={{ fontWeight: 600 }}>{r.compte}</Link>
                <div className="muted small sm-only">{r.regime}</div>{r.note && <div className="muted small">{r.note}</div>}</td>
              <td className="hide-sm muted">{r.regime}</td>
              <td className="r">{r.plus_value != null ? fmtEur(r.plus_value) : '—'}</td>
              <td className="r" style={{ fontWeight: 600 }}>{r.impot != null ? fmtEur(r.impot) : '—'}</td>
            </tr>))}</tbody>
        </table>
      </div>
      <p className="muted small" style={{ marginBottom: 0 }}>Taux 2026 : flat tax 31,4 %, prélèvements sociaux 18,6 % (17,2 % pour l'assurance-vie). Estimation pour une personne seule, sans option pour le barème ni moins-values reportées. Plus-value = valeur moins versements nets.</p>
    </section>
  )
}

const pct1 = (v) => (v == null ? '—' : `${v.toLocaleString('fr-FR', { maximumFractionDigits: 1 })}\u202f%`)

function Rebalance() {
  const [versement, setVersement] = useState(null)
  const [query, setQuery] = useState('')
  useEffect(() => {
    if (versement == null || DEMO) return
    const t = setTimeout(() => setQuery(`?versement=${versement}`), 350)
    return () => clearTimeout(t)
  }, [versement])
  const { data: r } = useApi('/api/rebalance' + query)
  if (!r) return null
  if (!r.cible_definie) return (
    <section className="card"><h2>Rééquilibrage</h2>
      <p className="muted small" style={{ margin: 0 }}>Indique la part visée pour chaque classe d'actifs dans l'onglet Allocation_cible de ton Excel (par exemple Actions 60 %, Livrets 20 %). L'app te dira où placer ton prochain versement.</p></section>)
  const v = versement ?? r.versement
  return (
    <section className="card">
      <div className="card-title"><h2>Rééquilibrage</h2><span className="muted small">écart maximal à la cible : {pct1(r.ecart_max)}</span></div>
      <div className="row" style={{ marginBottom: 14 }}>
        <label htmlFor="rb-v" className="small">Versement à répartir</label>
        <input id="rb-v" className="input num" style={{ width: 130 }} type="number" min="0" step="50" value={v}
          onChange={(e) => setVersement(Math.max(0, Number(e.target.value) || 0))} disabled={DEMO} />
        <span className="muted small">{DEMO ? 'Figé dans la démo en ligne.' : 'Par défaut : la somme des versements de tes Objectifs.'}</span>
      </div>
      <div className="alloc">
        {r.lignes.filter((l) => l.cible > 0 || l.part >= 0.5).map((l) => (
          <div key={l.classe} className="alloc-row">
            <div className="alloc-name"><i style={{ background: colorOf('classe', l.classe) }} />{l.classe}</div>
            <div className="alloc-track" aria-label={`${l.classe} : ${pct1(l.part)} pour une cible de ${pct1(l.cible)}`}>
              <div className="alloc-fill" style={{ width: `${Math.min(100, l.part)}%`, background: colorOf('classe', l.classe) }} />
              {l.cible > 0 && <div className="alloc-target" style={{ left: `${Math.min(100, l.cible)}%` }} />}
            </div>
            <div className="alloc-nums num small"><span>{pct1(l.part)}</span><span className="muted"> sur {pct1(l.cible)} visés</span></div>
            <div className="alloc-put num">{l.a_placer > 0.5 ? <span className="pill up">+{fmtEur(l.a_placer)}</span> : <span className="muted small">—</span>}</div>
          </div>))}
      </div>
      {r.note && <p className="small" style={{ color: 'var(--warning)' }}>{r.note}</p>}
      <p className="muted small" style={{ marginBottom: 0 }}>Barre : part actuelle. Trait vertical : ta cible. Le versement va d'abord aux classes sous leur cible, sans rien vendre.</p>
    </section>
  )
}
