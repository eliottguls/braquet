import { Link } from 'react-router-dom'
import { useApi, useApp, fmtEur, fmtPct, fmtDate, fmtMonth, colorOf } from '../lib.js'
import { Empty, ErrorBox } from '../components/ui.jsx'

// Bilan d'une page à imprimer ou à enregistrer en PDF (Imprimer > Enregistrer au format PDF).
export default function Bilan() {
  const { status } = useApp()
  const sum = useApi('/api/summary?view=net&period=1A')
  const acc = useApi('/api/accounts?period=1A')
  const ana = useApi('/api/analysis?period=1A')
  const goals = useApi('/api/goals')
  const tax = useApi('/api/taxes')
  const div = useApi('/api/dividends')
  const bud = useApi('/api/budget')
  if (status && !status.donnees) return <><div className="topbar"><h1>Bilan</h1></div><Empty /></>
  const s = sum.data, a = acc.data, p = ana.data?.portefeuille
  const today = new Date().toISOString().slice(0, 10)
  return (
    <>
      <div className="topbar no-print">
        <h1>Bilan</h1>
        <div className="row">
          <Link to="/" className="btn">Retour</Link>
          <button type="button" className="btn primary" onClick={() => window.print()}>Exporter en PDF</button>
        </div>
      </div>
      <p className="muted small no-print" style={{ marginTop: -8 }}>Dans la fenêtre d'impression, choisis « Enregistrer au format PDF ». Le mode discret masque aussi les montants du PDF.</p>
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
            <h2>Sur un an</h2>
            <dl className="report-facts">
              <div><dt>Variation du patrimoine net</dt><dd className="num">{fmtEur(s.variation.variation)} ({fmtPct(s.variation.variation_pct)})</dd></div>
              {p && <div><dt>Performance des placements</dt><dd className="num">{fmtPct(p.twr)}{p.indice ? `, ${p.indice} ${fmtPct(p.indice_perf)}` : ''}</dd></div>}
              {p && <div><dt>Rendement annuel (TRI)</dt><dd className="num">{fmtPct(p.tri)}</dd></div>}
              {div.data && <div><dt>Dividendes reçus</dt><dd className="num">{fmtEur(div.data.recu_12m)}</dd></div>}
              {tax.data && <div><dt>Impôt latent si tout était vendu</dt><dd className="num">{fmtEur(tax.data.impot)}</dd></div>}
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
            {goals.data && (
              <section className="report-sec">
                <h2>Objectifs</h2>
                <table className="data">
                  <tbody>{goals.data.objectifs.map((g) => (
                    <tr key={g.poche}><td>{g.nom}</td><td className="r">{fmtEur(g.actuel)} / {fmtEur(g.cible)}</td>
                      <td className="r">{g.progression != null ? `${Math.round(g.progression)} %` : '—'}</td></tr>))}</tbody>
                </table>
              </section>
            )}
          </div>
          <footer className="report-foot muted small">Établi par l'app Mon patrimoine à partir du classeur importé. Cours de bourse du {status?.cours_mis_a_jour ? fmtDate(status.cours_mis_a_jour.slice(0, 10)) : '—'}. Estimations, pas un conseil financier.</footer>
        </article>
      )}
    </>
  )
}
