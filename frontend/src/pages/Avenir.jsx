import { useEffect, useState } from 'react'
import { useApi, useApp, fmtEur, fmtPct, DEMO, SLIDERS } from '../lib.js'
import { Montant, Choix, Empty, ErrorBox, Repli, Skeleton } from '../components/ui.jsx'
import { FanChart } from '../components/charts.jsx'
import { ProjetsTabs } from './Objectifs.jsx'

export default function PageAvenir() {
  const { status } = useApp()
  return <><div className="topbar"><h1>Projets</h1><ProjetsTabs /></div>{status && !status.donnees ? <Empty /> : <Avenir />}</>
}

export function Range({ id, k, value, onChange, max: limite }) {
  const [min, max, step] = SLIDERS[k]
  const m = limite != null ? Math.min(max, limite) : max
  return <input id={id} type="range" min={min} max={m} step={step} value={Math.min(m, Math.max(min, value))} onChange={onChange} />
}

function Avenir() {
  const [ans, setAns] = useState(10)
  const [f, setF] = useState(null)
  const [query, setQuery] = useState('')
  const { data: s, error } = useApi('/api/projection' + query)
  useEffect(() => {
    if (!f) return
    const t = setTimeout(() => setQuery(`?epargne=${f.epargne}&place=${Math.min(f.place, f.epargne)}&rendement=${f.rendement}`), 300)
    return () => clearTimeout(t)
  }, [f])
  if (!s) return error ? <ErrorBox error={error} /> : <Skeleton hero />
  const v = f || { epargne: s.epargne, place: s.place, rendement: s.rendement }
  const set = (k) => (e) => setF({ ...v, [k]: Number(e.target.value) })
  const fin = s.serie[ans], h = s.habitudes
  return (
    <>
      <div className="home">
        <section className="home-main" aria-label="Ton patrimoine plus tard">
          <div className="muted">Dans {ans} ans, tu pourrais avoir environ</div>
          <Montant as="div" id="projection" className="big num" value={Math.round(fin.p50 / 100) * 100} />
          <div className="change">entre {fmtEur(Math.round(fin.p10 / 100) * 100)} et {fmtEur(Math.round(fin.p90 / 100) * 100)} dans 8 cas sur 10</div>
          <dl className="origin">
            <div><dt>Tu as déjà</dt><dd className="num">{fmtEur(s.depart)}</dd></div>
            <div><dt>Tu ajouterais</dt><dd className="num">{fmtEur(fin.verse - s.depart)}</dd></div>
            <div><dt>{fin.p50 >= fin.verse ? 'Gain estimé' : "Perdu avec l'inflation"}</dt><dd className="num">{fmtEur(Math.abs(fin.p50 - fin.verse))}</dd></div>
          </dl>
          <FanChart data={s.serie.slice(0, ans + 1)} />
          <Choix label="Horizon" style={{ marginTop: 12 }} options={[5, 10, 20, 30].map((n) => [n, `${n} ans`])} value={ans} onChange={setAns} />
        </section>
        <aside className="home-side">
          <section className="card">
            <h2>Et si tu changeais ?</h2>
            {!DEMO && <>
              <Curseur id="p-e" label="Mis de côté par mois" v={fmtEur(v.epargne)}><Range id="p-e" k="epargne" value={v.epargne} onChange={set('epargne')} /></Curseur>
              <Curseur id="p-p" label="Dont placé en Bourse" v={fmtEur(Math.min(v.place, v.epargne))}><Range id="p-p" k="place" value={v.place} max={v.epargne} onChange={set('place')} /></Curseur>
              <Curseur id="p-r" label="Rendement de la Bourse, par an" v={fmtPct(v.rendement, false)}><Range id="p-r" k="rendement" value={v.rendement} onChange={set('rendement')} /></Curseur></>}
            <p className="muted small">{h.epargne != null ? `Ta moyenne sur ${s.mois_observes} mois complets : ${fmtEur(h.epargne)} mis de côté par mois, dont ${fmtEur(h.place || 0)} en Bourse. Les gros achats ponctuels sont compris.` : "Pas encore assez d'historique pour connaître tes habitudes."}</p>
            {f && <button className="link plain" onClick={() => { setF(null); setQuery('') }}>Revenir à ma moyenne</button>}
          </section>
          {s.compte_courant > 0 && <section className="card"><h2>Argent qui dort</h2><div className="mid num">{fmtEur(s.compte_courant)}</div><small>sur tes comptes courants, sans rien rapporter. Avec {fmtPct(s.inflation, false)} d'inflation, cette somme perd environ {fmtEur(s.compte_courant * s.inflation / 100)} de pouvoir d'achat par an.</small></section>}
        </aside>
      </div>
      <div className="stack" style={{ marginTop: 24 }}>
        <Repli titre="Vivre de ton épargne" texte="Combien il faudrait pour ne plus dépendre d'un salaire">
          {s.cible == null ? <p className="muted" style={{ margin: 0 }}>Il me faut au moins 3 mois complets de dépenses pour l'estimer.</p> : <>
            <p style={{ marginTop: 0 }}>Tu dépenses environ {fmtEur(s.depenses_mensuelles)} par mois. En retirant {fmtPct(s.taux_retrait, false)} de ton patrimoine par an, il te faudrait <b className="num">{fmtEur(s.cible)}</b>.</p>
            <p>{s.annee_cible ? <>Avec les réglages ci-dessus, tu y arriverais vers <b>{s.annee_cible}</b>, une fois sur deux.</> : 'Avec les réglages ci-dessus, 30 ans ne suffisent pas.'}</p>
            <FanChart data={s.serie} target={s.cible} />
            <p className="muted small" style={{ marginBottom: 0 }}>Retirer 4 % par an est une règle courante, pas une garantie. Tes dépenses peuvent beaucoup changer, par exemple avec un loyer.</p></>}
        </Repli>
        <Repli titre="Comment c'est calculé" texte="Les hypothèses de cette projection">
          <p style={{ margin: 0 }}>Montants en euros d'aujourd'hui : {fmtPct(s.inflation, false)} d'inflation par an est déjà retiré. Seul l'argent placé ({fmtEur(s.en_bourse)}) suit la Bourse, avec des hausses et des baisses tirées au hasard dans {s.scenarios.toLocaleString('fr-FR')} scénarios. Tes comptes courants ne rapportent rien et tes livrets suivent les prix. Une projection n'est ni une promesse, ni un conseil.</p>
        </Repli>
      </div>
    </>
  )
}

function Curseur({ id, label, v, children }) {
  return <div className="curseur"><div className="spread"><label htmlFor={id}>{label}</label><b className="num">{v}</b></div>{children}</div>
}
