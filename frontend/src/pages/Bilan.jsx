import { useState } from 'react'
import { useApi, useApp, fmtEur, fmtSigned, fmtPct, fmtDate, fmtMonth, colorOf, tone } from '../lib.js'
import { Empty, ErrorBox, Skeleton } from '../components/ui.jsx'
import { EvolutionChart } from '../components/charts.jsx'

const nomMois = (m, annee = true) => fmtDate(m + '-01', { month: 'long', ...(annee ? { year: 'numeric' } : {}) })

export default function Bilan() {
  const { status } = useApp()
  const [vue, setVue] = useState('mois')
  if (status && !status.donnees) return <><div className="topbar"><h1>Bilans</h1></div><Empty /></>
  return (
    <>
      <div className="topbar no-print"><h1>Bilans</h1>
        <div className="chips" role="group" aria-label="Type de bilan">{[['mois', 'Mon mois'], ['complet', 'Complet']].map(([k, l]) => <button key={k} className={'chip' + (vue === k ? ' on' : '')} aria-pressed={vue === k} onClick={() => setVue(k)}>{l}</button>)}</div>
        <button type="button" className="btn" onClick={() => window.print()} title="Choisis « Enregistrer au format PDF » dans la fenêtre d'impression">Imprimer ou PDF</button></div>
      {vue === 'mois' ? <Mois /> : <Complet />}
    </>
  )
}

function Mois() {
  const [mois, setMois] = useState(null)
  const { data: r, error, loading } = useApi(`/api/bilan-mensuel${mois ? `?mois=${mois}` : ''}`)
  if (!r) return error ? <ErrorBox error={error} /> : <Skeleton hero />
  if (r.vide) return <div className="card empty"><h2>Pas encore de bilan</h2><p className="muted">Il arrivera après ton premier mois de données.</p></div>
  const M = r.mois_disponibles, i = M.indexOf(r.mois), b = r.budget, p = b?.precedent
  const ecart = p ? b.depense - p.depenses : null
  const autres = b ? b.autres_mouvements : 0
  return (
    <article className={'report' + (loading ? ' loading' : '')}>
      <div className="month-nav no-print" role="group" aria-label="Mois">
        <button className="btn" onClick={() => setMois(M[i - 1])} disabled={i <= 0} aria-label="Mois précédent">‹</button>
        <select className="select" aria-label="Choisir le mois" value={r.mois} onChange={(e) => setMois(e.target.value)}>{[...M].reverse().map((m) => <option key={m} value={m}>{nomMois(m)}</option>)}</select>
        <button className="btn" onClick={() => setMois(M[i + 1])} disabled={i >= M.length - 1} aria-label="Mois suivant">›</button>
      </div>
      <header style={{ marginTop: 20 }}>
        <div className="report-kicker">Ton mois de {nomMois(r.mois)}</div>
        <div className="report-date">{r.en_cours ? `En cours, chiffres au ${fmtDate(r.au)}` : `Du ${fmtDate(r.du)} au ${fmtDate(r.au)}`}</div>
      </header>
      <p className="recit">Ton patrimoine est passé de <b className="num">{fmtEur(r.debut)}</b> à <b className="num">{fmtEur(r.fin)}</b>, soit <b className={'num ' + tone(r.variation)}>{fmtSigned(r.variation)}</b>.</p>
      <EvolutionChart data={r.serie} height={180} label="Patrimoine net" />

      <section className="report-sec"><h2>D'où ça vient</h2>
        <dl className="facts">
          <div><dt>{r.mis_de_cote >= 0 ? 'Argent mis de côté' : 'Pris sur tes comptes'}</dt><dd className="num">{fmtSigned(r.mis_de_cote)}</dd></div>
          {r.bourse != null && <div><dt>{r.bourse >= 0 ? 'Gagné en Bourse' : 'Perdu en Bourse'}{r.perf != null && <small>Tes placements : {fmtPct(r.perf)}{r.indice_perf != null && `, ${r.indice === 'CW8.PA' ? 'un ETF Monde' : r.indice} : ${fmtPct(r.indice_perf)}`}</small>}</dt><dd className={'num ' + tone(r.bourse)}>{fmtSigned(r.bourse)}</dd></div>}
          {r.credit != null && <div><dt>Crédit remboursé</dt><dd className="num">{fmtSigned(r.credit)}</dd></div>}
        </dl></section>

      {b ? <>
        <section className="report-sec"><h2>Ton budget</h2>
          <dl className="facts">
            <div><dt>Reçu</dt><dd className="num">{fmtEur(b.recu)}</dd></div>
            <div><dt>Dépensé{p && <small>{Math.abs(ecart) < 1 ? 'Autant' : `${fmtEur(Math.abs(ecart))} de ${ecart > 0 ? 'plus' : 'moins'}`} qu'en {nomMois(p.mois, false)}{p.meme_date ? ' à la même date' : ''}</small>}</dt><dd className="num">{fmtEur(b.depense)}</dd></div>
            <div><dt>Reçu moins dépensé</dt><dd className="num">{fmtSigned(b.reste)}</dd></div>
            {Math.abs(autres) >= 1 && <div><dt>Autres mouvements<small>Virements en cours, ou vers un compte que Braquet ne voit pas</small></dt><dd className="num">{fmtSigned(autres)}</dd></div>}
          </dl></section>
        <div className="report-cols">
          {b.ecarts.length > 0 && <section className="report-sec"><h2>Ce qui a changé</h2>
            <dl className="facts">{b.ecarts.map((c) => <div key={c.nom}><dt>{c.nom === 'À catégoriser' ? 'À classer' : c.nom}<small>{fmtEur(c.valeur)} ce mois-ci</small></dt><dd className="num">{fmtSigned(c.ecart)}</dd></div>)}</dl></section>}
          <section className="report-sec"><h2>Plus grosses dépenses</h2>
            <dl className="facts">{b.plus_gros.map((x, k) => <div key={k}><dt>{x.nom}<small>{fmtDate(x.date, { day: 'numeric', month: 'long' })}</small></dt><dd className="num">{fmtEur(x.montant)}</dd></div>)}</dl></section>
        </div>
        {b.hausses.length > 0 && <p className="recit">Abonnements en hausse : {b.hausses.map((h) => `${h.nom} (+${fmtEur(h.hausse, 2)})`).join(', ')}.</p>}
      </> : <p className="muted">Pas de dépenses connues ce mois-ci.</p>}
      <footer className="report-foot muted small">Établi par Braquet avec les comptes que tu as reliés. Pas un conseil financier.</footer>
    </article>
  )
}

// Bilan d'une page à imprimer ou à enregistrer en PDF
function Complet() {
  const { status } = useApp()
  const sum = useApi('/api/summary?view=net&period=1A')
  const acc = useApi('/api/accounts?period=1A')
  const ana = useApi('/api/analysis?period=1A')
  const goals = useApi('/api/goals')
  const tax = useApi('/api/taxes')
  const div = useApi('/api/dividends')
  const bud = useApi('/api/budget')
  const s = sum.data, a = acc.data, p = ana.data?.portefeuille
  const today = new Date().toLocaleDateString('sv')
  if (!s || !a) return sum.error ? <ErrorBox error={sum.error} /> : <Skeleton />
  return (
    <>
      <ErrorBox error={sum.error} />
      {s && a && (
        <article className="report">
          <header className="report-head">
            <div>
              <div className="report-kicker">Bilan patrimonial</div>
              <div className="report-date">au {fmtDate(today, { day: 'numeric', month: 'long', year: 'numeric' })}</div>
            </div>
            <div className="report-total">
              <div className="muted small">Patrimoine net</div>
              <div className="report-amount num">{fmtEur(s.totaux.net)}</div>
              <div className="small muted">Brut {fmtEur(s.totaux.brut)}, dettes {fmtEur(s.totaux.brut - s.totaux.net)}</div>
            </div>
          </header>

          <section className="report-sec">
            <h2>{s.debut > `${Number(today.slice(0, 4)) - 1}${today.slice(4)}` ? `Depuis le ${fmtDate(s.debut)}` : 'Sur un an'}</h2>
            <dl className="report-facts">
              <div><dt>Variation du patrimoine net</dt><dd className="num">{fmtEur(s.variation.variation)} ({fmtPct(s.variation.variation_pct)})</dd></div>
              {p && <div><dt>Performance des placements</dt><dd className="num">{fmtPct(p.twr)}{p.indice ? `, ${p.indice === 'CW8.PA' ? 'ETF Monde' : p.indice} ${fmtPct(p.indice_perf)}` : ''}</dd></div>}
              {p && <div><dt>Rendement de ton argent, par an</dt><dd className="num">{fmtPct(p.tri)}</dd></div>}
              {div.data && <div><dt>Dividendes reçus</dt><dd className="num">{fmtEur(div.data.recu_12m)}</dd></div>}
              {tax.data && <div><dt>Impôt si tu vendais tout</dt><dd className="num">{fmtEur(tax.data.impot)}</dd></div>}
              {bud.data?.mois && <div><dt>Budget de {fmtMonth(bud.data.mois + '-01')}</dt><dd className="num">{fmtEur(bud.data.revenus)} de revenus, {fmtEur(bud.data.depenses)} de dépenses</dd></div>}
            </dl>
          </section>

          <section className="report-sec">
            <h2>Comptes</h2>
            <table className="data">
              <thead><tr><th>Compte</th><th className="hide-sm">Établissement</th><th className="r">Valeur</th><th className="r">Sur un an</th></tr></thead>
              <tbody>{a.groupes.map((g) => [
                <tr key={g.categorie} className="report-group"><td colSpan={2}><i style={{ background: colorOf('categorie', g.categorie) }} />{g.categorie}</td><td className="r">{fmtEur(g.total)}</td><td /></tr>,
                ...g.comptes.map((c) => (
                  <tr key={c.id}><td style={{ paddingLeft: 26 }}>{c.nom}</td><td className="hide-sm muted">{c.etablissement || ''}</td>
                    <td className="r">{fmtEur(c.valeur)}</td><td className="r">{c.variation != null ? fmtEur(c.variation) : '—'}</td></tr>)),
              ])}</tbody>
            </table>
          </section>

          <div className="report-cols">
            <section className="report-sec">
              <h2>Répartition</h2>
              <table className="data">
                <tbody>{s.repartition.classes.map((c) => (
                  <tr key={c.nom}><td><i className="sw" style={{ background: colorOf('classe', c.nom) }} />{c.nom}</td>
                    <td className="r">{fmtEur(c.valeur)}</td><td className="r">{fmtPct(c.part, false)}</td></tr>))}</tbody>
              </table>
            </section>
            {goals.data?.objectifs.length > 0 && (
              <section className="report-sec">
                <h2>Projets</h2>
                <table className="data">
                  <tbody>{goals.data.objectifs.map((g) => (
                    <tr key={g.poche}><td>{g.nom}</td><td className="r">{fmtEur(g.actuel)} / {fmtEur(g.cible)}</td>
                      <td className="r">{g.progression != null ? `${Math.round(g.progression)} %` : '—'}</td></tr>))}</tbody>
                </table>
              </section>
            )}
          </div>
          <footer className="report-foot muted small">Établi par Braquet avec les comptes que tu as reliés. Cours de bourse du {status?.cours_mis_a_jour ? fmtDate(status.cours_mis_a_jour.slice(0, 10)) : '—'}. Estimations, pas un conseil financier.</footer>
        </article>
      )}
    </>
  )
}
