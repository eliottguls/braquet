import { useEffect, useState } from 'react'
import { api, useApi, useApp, fmtEur, fmtSigned, fmtPct, fmtDate, periodLong, colorOf, tone, DEMO } from '../lib.js'
import { Range } from './Avenir.jsx'
import { Link } from 'react-router-dom'
import { Montant, PeriodChips, Empty, ErrorBox, Repli, Skeleton } from '../components/ui.jsx'
import { CompareChart, MonthBars, FeesChart, BarList } from '../components/charts.jsx'

const post = (path, body) => api(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
const INDICE = (t) => (t === 'CW8.PA' ? 'un ETF Monde' : t)

export default function Analyse() {
  const { period, status } = useApp()
  const { data, error, loading } = useApi(`/api/analysis?period=${period}`)
  const { data: h } = useApi(`/api/placements?period=${period}`)
  const { data: d } = useApi('/api/diversification')
  const titre = <div className="topbar"><h1>Placements</h1></div>
  if (status && !status.donnees) return <>{titre}<Empty /></>
  if (!data || !h) return <>{titre}{error ? <ErrorBox error={error} /> : <Skeleton hero />}</>
  if (h.vide) return <>{titre}<div className="card empty"><h2>Aucun placement pour le moment</h2><p className="muted">Ajoute ton PEA ou ton compte-titres avec le fichier de positions de ta banque.</p><Link to="/reglages" className="btn primary">Ajouter un compte</Link></div></>
  const p = data.portefeuille, q = h.equivalent, g = h.gain_periode
  const depuis = period === 'TOUT' || h.repris ? `depuis le ${fmtDate(h.debut)}` : periodLong(period)
  return (
    <>
      {titre}
      <ErrorBox error={error} />
      <div className={'home' + (loading ? ' loading' : '')}>
        <section className="home-main" aria-label="Valeur de tes placements">
          <div className="muted">Tes placements valent</div>
          <Montant as="div" id="placements" className="big num" value={h.valeur} />
          {g != null && <div className="change"><strong className={'num ' + tone(g)}>{fmtSigned(g)}</strong> {g >= 0 ? 'gagnés' : 'perdus'} {depuis}, hors versements</div>}
          <dl className="origin">
            <div><dt>Versé en tout</dt><dd className="num">{fmtEur(h.verse)}</dd></div>
            <div><dt>{h.gain >= 0 ? 'Gagné' : 'Perdu'} depuis l'ouverture</dt><dd className={'num ' + tone(h.gain)}>{fmtSigned(h.gain)}</dd></div>
            <div><dt>Pas encore investi</dt><dd className="num">{fmtEur(h.especes, h.especes < 100 ? 2 : 0)}</dd></div>
          </dl>
          <CompareChart data={p.serie} indexName={p.indice} />
          {q && <p className="compare">Le même argent, versé aux mêmes dates dans {INDICE(q.indice)}, vaudrait <b className="num">{fmtEur(q.valeur)}</b>{Math.abs(q.ecart) >= 1 && <>, soit <b className="num">{fmtEur(Math.abs(q.ecart))} de {q.ecart < 0 ? 'plus' : 'moins'}</b> que toi</>}. <span className="muted">Calculé {depuis}. Le passé ne dit rien du futur.</span></p>}
          <PeriodChips />
        </section>

        <section className="home-money">
          <h2>Ce que tu détiens</h2>
          {h.lignes.map((l) => (
            <Link key={l.isin} to={`/titre/${encodeURIComponent(l.isin)}`} className="money-row">
              <i style={{ background: colorOf('classe', l.classe) }} />
              <span className="grow"><b>{l.nom}</b><small>{l.part != null ? `${l.part.toLocaleString('fr-FR')} % de tes placements` : 'Cours manquant'}</small></span>
              <span className="amount num"><b>{l.valeur != null ? fmtEur(l.valeur) : '—'}</b><small className={tone(l.plus_value)}>{fmtSigned(l.plus_value)} ({fmtPct(l.plus_value_pct)})</small></span>
            </Link>))}
          <p className="muted small">Gain ou perte par rapport à ton prix d'achat moyen. Touche une ligne pour son cours et ce qu'elle contient.</p>
        </section>

        <aside className="home-side">
          <Note d={d} />
          <Mensuel />
        </aside>
      </div>

      <div className="stack" style={{ marginTop: 32 }}>
        <Contenu d={d} />
        <Repli titre="Frais" texte="Ce que tes placements te coûtent, chaque année et à long terme"><Fees /></Repli>
        <Repli titre="Dividendes" texte="Reçus et à venir"><Dividends /></Repli>
        <Repli titre="Impôts si tu vendais" texte="Estimation si tout était vendu aujourd'hui"><Taxes /></Repli>
        <Repli titre="Répartition visée" texte="Où placer ton prochain versement"><Rebalance /></Repli>
        <Repli titre="Versements par mois" texte="Argent ajouté à tes placements, retraits déduits"><MonthBars data={data.versements} color="#5cc9b5" /></Repli>
        <Repli titre="Chiffres détaillés" texte={`Mesures utilisées par les professionnels, ${depuis}`}>
          <dl className="facts">
            <div><dt>Évolution des placements seuls<small>Sans tenir compte du moment de tes versements (TWR)</small></dt><dd className="num">{fmtPct(p.twr)}</dd></div>
            <div><dt>{p.indice === 'CW8.PA' ? 'ETF Monde' : p.indice}<small>Même période</small></dt><dd className="num">{fmtPct(p.indice_perf)}</dd></div>
            <div><dt>Rendement de ton argent, par an<small>Selon les dates de tes versements (TRI)</small></dt><dd className="num">{fmtPct(p.tri)}</dd></div>
            <div><dt>Déjà encaissé par des ventes<small>Depuis l'ouverture</small></dt><dd className="num">{fmtSigned(p.plus_values_realisees)}</dd></div>
            <div><dt>Frais de courtage et de compte payés<small>Depuis l'ouverture</small></dt><dd className="num">{fmtEur(p.frais)}</dd></div>
          </dl>
        </Repli>
      </div>
    </>
  )
}

function Note({ d }) {
  if (!d?.lignes) return null
  const n = d.note
  return (
    <section className="card">
      <h2>Diversification</h2>
      {n ? <>
        <div className="mid num">{n.points}<span className="muted" style={{ fontSize: 'var(--t2)' }}> sur {n.sur}</span></div>
        {n.criteres.map((c) => (
          <div key={c.nom} className="crit"><span className="grow"><b>{c.nom}</b><small>{c.texte}</small></span>
            <span className="dots" role="img" aria-label={`${c.points} sur ${c.sur}`}>{Array.from({ length: c.sur }, (_, i) => <i key={i} className={i < c.points ? 'on' : ''} />)}</span></div>))}
        <details className="small"><summary>Comment la note est calculée</summary>
          <p>Entreprises : 3 points à partir de 500, 2 à partir de 100, 1 à partir de 20.</p>
          <p>Pays : 2 points si 5 pays pèsent chacun 2 % ou plus, 1 point à partir de 2. Un point de plus si le premier pays pèse 65 % au maximum.</p>
          <p>Secteurs : 2 points si le premier pèse 30 % au maximum, 1 point jusqu'à 45 %.</p>
          <p>Plus grosse entreprise : 2 points jusqu'à 5 %, 1 point jusqu'à 10 %.</p>
          <p>Ces seuils sont ceux de Braquet : un repère, pas un conseil.</p></details>
      </> : <p className="muted small" style={{ margin: 0 }}>Pas de note : je ne connais le contenu que de {d.couverture?.toLocaleString('fr-FR')} % de tes placements.</p>}
    </section>
  )
}

function Contenu({ d }) {
  const [tout, setTout] = useState(false)
  if (!d?.pays?.length) return null
  const lim = (r) => (tout ? r : r.slice(0, 5))
  return (
    <section className="card">
      <div className="card-title"><h2>Ce qu'il y a dans tes placements</h2><button className="link plain" onClick={() => setTout(!tout)}>{tout ? 'Réduire' : 'Tout voir'}</button></div>
      <div className="grid3">
        <div><h3 className="small muted">Pays</h3><BarList rows={lim(d.pays)} /></div>
        <div><h3 className="small muted">Secteurs</h3><BarList rows={lim(d.secteurs_reels)} /></div>
        <div><h3 className="small muted">Plus grosses entreprises</h3><BarList rows={lim(d.entreprises)} /></div>
      </div>
      <p className="muted small" style={{ marginBottom: 0 }}>
        {d.sources.map((s) => `${s.nom} : ${s.indice}, ${s.source} du ${fmtDate(s.date)}`).join('. ')}{d.sources.length > 0 && '.'}
        {d.sans_detail.length > 0 && ` Contenu inconnu, donc non compté : ${d.sans_detail.join(', ')}.`}</p>
    </section>
  )
}

const MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']
const teinte = (v) => (v == null ? undefined : `rgba(${v >= 0 ? '79, 195, 138' : '242, 125, 125'}, ${Math.min(0.55, 0.08 + Math.abs(v) / 14)})`)

function Mensuel() {
  const { data } = useApi('/api/performance-mensuelle')
  const [i, setI] = useState(0)
  const a = data?.annees?.[i]
  if (!a) return null
  const vus = a.mois.map((v, k) => [MOIS[k], v]).filter(([, v]) => v != null)
  return (
    <section className="card">
      <div className="card-title"><h2>Mois par mois</h2>
        {data.annees.length > 1 ? <select className="select" aria-label="Année" value={i} onChange={(e) => setI(Number(e.target.value))}>{data.annees.map((x, k) => <option key={x.annee} value={k}>{x.annee}</option>)}</select> : <span>{a.annee}</span>}</div>
      <div className="heat trois">{vus.map(([m, v]) => <div key={m} style={{ background: teinte(v) }}><span>{m}</span><b className="num">{fmtPct(v)}</b></div>)}</div>
      <p className="muted small" style={{ marginBottom: 0 }}>{fmtPct(a.total)} en {a.annee}, hors versements.</p>
    </section>
  )
}

const LEVELS = { 'élevé': ['#f27d7d', '!'], moyen: ['#fbb315', '~'], faible: ['#7ccf86', '✓'] }

function Fees() {
  const { data: f } = useApi('/api/fees')
  if (!f) return null
  if (!f.lignes.length) return (
    <p className="muted small" style={{ margin: 0 }}>Les frais annuels de tes placements ne sont pas connus.</p>)
  return (
    <div>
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
            const [c, ic] = LEVELS[l.niveau] || ['#b3b4bd', '•']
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
      <p className="muted small" style={{ marginBottom: 0 }}>Ces frais sont déjà déduits du cours, tu ne les vois pas passer. Calcul sur {fmtEur(f.capital)}, sans nouveaux versements. Repères de Braquet : « élevé » à partir de 0,5 % par an pour un fonds, 0,6 % pour un contrat.</p>
    </div>
  )
}

function Dividends() {
  const { data: d } = useApi('/api/dividends')
  if (!d) return null
  const has = d.recu_total || d.a_venir_12m
  const past = d.mois.filter((m) => !m.futur).map((m) => ({ mois: m.mois, montant: m.recu }))
  const next = d.mois.filter((m) => m.futur).map((m) => ({ mois: m.mois, montant: m.prevu }))
  return (
    <div>
      {d.reinvestis?.length > 0 && <p style={{ marginTop: 0 }}>{d.reinvestis.join(' et ')} {d.reinvestis.length > 1 ? 'réinvestissent' : 'réinvestit'} les dividendes automatiquement : rien n'arrive sur ton compte, c'est déjà compté dans {d.reinvestis.length > 1 ? 'leur' : 'son'} cours.</p>}
      {!has && d.reinvestis?.length > 0 && d.reinvestis.length === d.titres_detenus ? null : !has ? <p className="muted small" style={{ margin: 0 }}>Aucun dividende reçu pour le moment.</p> : <>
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
              <div key={i} className="spread small" style={{ padding: '8px 0', borderBottom: '1px solid var(--border)' }}>
                <span><span className="num">{fmtDate(x.date, { day: '2-digit', month: 'short', year: 'numeric' })}</span> <span className="muted">{x.nom}</span></span>
                <span className="num" style={{ fontWeight: 600 }}>{fmtEur(x.montant, 2)}</span>
              </div>)) : <div className="muted small">Aucun versement attendu.</div>}
          </div>
        </div>
      </>}
    </div>
  )
}

function Taxes() {
  const { data: t, reload } = useApi('/api/taxes')
  const [err, setErr] = useState(null)
  const ouvrir = async (id, date) => { if (!date) return; setErr(null); try { await post('/api/ouverture', { id_compte: id, date }); reload() } catch (e) { setErr(e) } }
  if (!t || !t.comptes.length) return null
  return (
    <div>
      <ErrorBox error={err} />
      {!DEMO && t.comptes.filter((c) => c.type === 'PEA' && c.note === "Date d'ouverture inconnue").map((c) => (
        <form key={c.id} className="row ask" onSubmit={(e) => { e.preventDefault(); ouvrir(c.id, e.target.elements.date.value) }}>
          <label htmlFor={`ouv-${c.id}`}>{c.compte} : quand l'as-tu ouvert ? Après 5 ans, l'impôt baisse.</label>
          <input id={`ouv-${c.id}`} name="date" type="date" required className="input" style={{ width: 'auto' }} max={new Date().toLocaleDateString('sv')} />
          <button className="btn primary">Enregistrer</button>
        </form>))}
      <div className="kpis" style={{ marginBottom: 16 }}>
        <div className="kpi"><div className="muted small">Impôt estimé</div><div className="v num">{fmtEur(t.impot)}</div><div className="muted small">{t.taux_moyen != null ? `${fmtPct(t.taux_moyen, false)} de la valeur` : ' '}</div></div>
        <div className="kpi"><div className="muted small">Net après impôt</div><div className="v num">{fmtEur(t.net)}</div><div className="muted small">sur {fmtEur(t.valeur)} brut</div></div>
      </div>
      <div className="table-wrap">
        <table className="data">
          <thead><tr><th>Compte</th><th className="hide-sm">Régime</th><th className="r">Plus-value</th><th className="r">Impôt</th></tr></thead>
          <tbody>{t.comptes.filter((r) => r.type !== 'Compte courant').map((r) => (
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
    </div>
  )
}

const pct1 = (v) => (v == null ? '—' : `${v.toLocaleString('fr-FR', { maximumFractionDigits: 1 })}\u202f%`)

function Rebalance() {
  const [versement, setVersement] = useState(null)
  const [query, setQuery] = useState('')
  useEffect(() => {
    if (versement == null) return
    const t = setTimeout(() => setQuery(`?versement=${versement}`), 350)
    return () => clearTimeout(t)
  }, [versement])
  const { data: r, reload } = useApi('/api/rebalance' + query)
  const [edit, setEdit] = useState(false)
  if (!r) return null
  if (!r.cible_definie) return (
    DEMO ? <p className="muted small" style={{ margin: 0 }}>Aucune répartition visée.</p> : <Cible r={r} done={reload} />)
  if (edit) return <Cible r={r} done={() => { setEdit(false); reload() }} />
  const v = versement ?? r.versement
  return (
    <div>
      <div className="card-title"><span className="muted small">Écart le plus grand avec ton choix : {pct1(r.ecart_max)}</span>{!DEMO && <button className="btn" onClick={() => setEdit(true)}>Modifier</button>}</div>
      <div className="slider-row">
        <label htmlFor="rb-v" className="small">Versement à répartir</label>
        <Range id="rb-v" k="reequilibrage" value={v} onChange={(e) => setVersement(Number(e.target.value))} />
        <span className="num small r">{fmtEur(v)}</span>
      </div>
      <p className="muted small" style={{ marginTop: 0 }}>{DEMO ? 'Par paliers de 100 € dans la démo en ligne.' : 'Par défaut : la somme des versements de tes Objectifs.'}</p>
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
    </div>
  )
}

const CLASSES = ['Actions', 'Obligations', 'Livrets', 'Liquidités', 'Immobilier']

function Cible({ r, done }) {
  const noms = [...new Set([...r.lignes.map((l) => l.classe), ...CLASSES])]
  const [v, setV] = useState(() => Object.fromEntries(noms.map((n) => [n, r.lignes.find((l) => l.classe === n)?.cible ?? ''])))
  const [err, setErr] = useState(null)
  const tot = noms.reduce((s, n) => s + (Number(String(v[n]).replace(',', '.')) || 0), 0)
  const save = async (e) => {
    e.preventDefault(); setErr(null)
    try { await post('/api/cible', { parts: Object.fromEntries(noms.map((n) => [n, Number(String(v[n]).replace(',', '.')) || 0])) }); done() } catch (x) { setErr(x) }
  }
  return (
    <form onSubmit={save}>
      <p style={{ marginTop: 0 }}>Choisis la part que tu veux pour chaque type de placement. Braquet te dira ensuite où mettre ton prochain versement, sans rien vendre.</p>
      {noms.map((n) => (
        <div key={n} className="spread cible"><label htmlFor={`c-${n}`}>{n} <span className="muted small">aujourd'hui {pct1(r.lignes.find((l) => l.classe === n)?.part ?? 0)}</span></label>
          <span className="row" style={{ gap: 8 }}><input id={`c-${n}`} className="input num" inputMode="decimal" style={{ width: 76, textAlign: 'right' }} value={v[n]} placeholder="0" onChange={(e) => setV({ ...v, [n]: e.target.value })} /> %</span></div>))}
      <div className="row" style={{ marginTop: 12 }}><button className="btn primary" disabled={Math.abs(tot - 100) > 0.5}>Enregistrer</button><span className="num muted">Total : {tot.toLocaleString('fr-FR')} % sur 100</span></div>
      <ErrorBox error={err} />
    </form>
  )
}
