import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, useApi, useApp, fmtEur, fmtPct, colorOf, isDiscret, DEMO } from '../lib.js'
import { Empty, ErrorBox, Repli, Skeleton } from '../components/ui.jsx'

const nombre = (v) => Number(String(v).replace(/\s/g, '').replace(',', '.'))
const POST = (body) => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
const duree = (n) => { const y = Math.floor(n / 12), m = n % 12; return [y && `${y} an${y > 1 ? 's' : ''}`, m && `${m} mois`].filter(Boolean).join(' ') }
const MOIS = Array.from({ length: 12 }, (_, i) => new Date(2000, i, 1).toLocaleDateString('fr-FR', { month: 'long' }))
// n mois après aujourd'hui, selon la date du serveur
const quand = (s, n, court) => new Date(s.annee, s.mois_actuel - 1 + n, 1).toLocaleDateString('fr-FR', { month: court ? 'short' : 'long', year: 'numeric' })
const rond = (v) => { const p = 10 ** Math.floor(Math.log10(v)); return [1, 2, 5, 10].find((k) => k * p >= v) * p }
// bornes fixées à l'ouverture, pour que le curseur ne glisse pas sous le doigt
const bornes = (s) => Object.fromEntries(s.poches.map((p) => {
  const max = rond(Math.max(5000, p.cible * 2))
  return [p.id, { cible: [max / 200, max, max / 200], mois: [1, p.ferme ? 600 : Math.max(180, Math.min(600, p.mois * 2)), 1], versement: [0, rond(Math.max(500, p.versement * 2, s.capacite)), 5] }]
}))

const corps = (s) => ({
  salaire: s.salaire, depenses: s.depenses, prime: s.prime, prime_mois: s.prime_mois, prime_poche: s.prime_poche, reste_poche: s.reste_poche,
  poches: s.poches.map(({ id, cible, mois, versement, taux, ferme, pause, tous_les }) => ({ id, cible, mois, versement, taux, ferme, pause, tous_les })),
})

export default function Jauges() {
  const { status } = useApp()
  const { data, error, reload } = useApi('/api/poches')
  const [s, setS] = useState(null)
  const [lim, setLim] = useState({})
  const [modif, setModif] = useState(false)
  const [err, setErr] = useState(null)
  const [info, setInfo] = useState('')
  const dernier = useRef(null)      // dernier état voulu
  const attente = useRef([])        // changements pas encore calculés
  const occupe = useRef(false)
  const session = useRef(0)         // une annulation ou un rechargement rend les réponses en cours caduques

  useEffect(() => {
    if (!data) return
    session.current += 1
    attente.current = []; dernier.current = data
    setS(data); setLim(bornes(data)); setModif(false)
  }, [data])

  if (status && !status.donnees) return <><Titre /><Empty /></>
  if (!s) return <><Titre />{error ? <ErrorBox error={error} /> : <Skeleton hero />}</>

  // Une seule requête à la fois ; pendant ce temps, on ne garde que le dernier mouvement de chaque jauge.
  const calculer = async () => {
    if (occupe.current) return
    occupe.current = true
    try {
      while (attente.current.length) {
        const ch = attente.current.shift(), moi = session.current
        const r = await api('/api/poches/calcul', POST({ ...corps(dernier.current), change: ch }))
        if (moi !== session.current) continue
        const cur = dernier.current, encore = attente.current
        // une valeur bougée pendant le calcul garde la position du doigt
        const poches = r.poches.map((p) => {
          const c = cur.poches.find((x) => x.id === p.id), keep = {}
          encore.filter((x) => x.id === p.id).forEach((x) => { keep[x.champ] = c[x.champ] })
          return { ...p, ...keep }
        })
        const global = Object.fromEntries(encore.filter((x) => !x.id && x.champ in cur).map((x) => [x.champ, cur[x.champ]]))
        dernier.current = { ...r, ...global, poches }
        setS(dernier.current); setErr(null)
      }
    } catch (x) { attente.current = []; setErr(x) }
    occupe.current = false
  }
  const noter = (ch) => {
    attente.current = [...attente.current.filter((x) => x.champ !== ch.champ || x.id !== ch.id), ch]
    setModif(true); setInfo(''); calculer()
  }
  const regler = (champ, v, plus) => { dernier.current = { ...dernier.current, [champ]: v }; setS(dernier.current); noter({ champ, ...plus }) }
  const poche = (id, champ, v) => {
    dernier.current = { ...dernier.current, poches: dernier.current.poches.map((p) => (p.id === id ? { ...p, [champ]: v } : p)) }
    setS(dernier.current); noter({ id, champ })
  }
  const deplacer = (i, d) => {
    const l = [...dernier.current.poches]; [l[i], l[i + d]] = [l[i + d], l[i]]
    dernier.current = { ...dernier.current, poches: l }; setS(dernier.current); noter({ champ: 'ordre' })
  }
  const enregistrer = async () => {
    try { await api('/api/poches', POST(corps(dernier.current))); setInfo('Réglages enregistrés.'); setErr(null); reload() } catch (x) { setErr(x) }
  }
  const annuler = () => { setErr(null); reload() }
  const P = s.poches, manque = s.ecart < -0.5

  if (!P.length) return <><Titre /><div className="card empty"><h2>Aucune poche à régler</h2>
    <p className="muted">Crée une poche avec un montant et une date. Tu pourras ensuite bouger ses jauges et voir tout de suite ce que ça change.</p>
    {!DEMO && <Link to="/objectifs" className="btn primary">Créer une poche</Link>}</div></>
  return (
    <>
      <Titre />
      <div className={'bilan-jauges' + (manque ? ' manque' : '')}>
        <div className="grow" role="status"><b className="mid num">{manque ? 'Il manque' : 'Il reste'} {fmtEur(Math.abs(s.ecart))} par mois</b>
          <small className="num">{fmtEur(s.demande)} demandés, {fmtEur(s.capacite)} possibles</small></div>
        {modif && <div className="row"><button className="btn primary" onClick={enregistrer}>Enregistrer</button><button className="btn" onClick={annuler}>Annuler</button></div>}
      </div>
      <ErrorBox error={err || error} />
      <p className="muted" role="status" style={{ margin: '0 0 18px' }}>{info || 'Bouge une jauge, tout se recalcule. Rien ne change dans Braquet tant que tu n\'enregistres pas.'}</p>
      <div className="jauges">
        <div className="jauges-vue">
          <section className="card"><h2>Ce que tes poches demandent chaque mois</h2>
            <Escalier s={s} />
            <dl className="facts">{s.phases.map((f) => { const r = s.capacite - f.total; return <div key={f.a}><dt>{f.de ? 'Puis jusqu\'à' : 'Jusqu\'à'} {quand(s, f.a)}<small className="num">{fmtEur(f.total)} demandés</small></dt><dd className={'num' + (r < -0.5 ? ' alerte' : '')}>{r < -0.5 ? 'manque' : 'reste'} {fmtEur(Math.abs(r))}</dd></div> })}</dl>
          </section>
          <section className="card"><h2>Ce que tu peux mettre de côté</h2>
            {s.mesure && <p className="muted small">Au départ, Braquet prend tes moyennes mesurées. Corrige-les si ta situation change, par exemple avec un loyer.</p>}
            <Jauge id="salaire" label="Salaire net par mois" v={s.salaire} b={[0, Math.max(4000, rond(s.salaire)), 10]} set={(v) => regler('salaire', v)} />
            <Jauge id="depenses" label="Dépenses par mois" v={s.depenses} b={[0, Math.max(3000, rond(s.depenses || 1)), 10]} set={(v) => regler('depenses', v)} />
            <Jauge id="prime" label="Prime par an" v={s.prime} b={[0, Math.max(6000, rond(s.prime || 1)), 50]} set={(v) => regler('prime', v)} />
            <div className="champs" style={{ marginTop: 10 }}>
              <label>La prime va dans<select className="select" value={s.prime_poche || ''} onChange={(e) => regler('prime_poche', e.target.value || null, { ancien: s.prime_poche })}><option value="">Pas comptée</option>{P.map((p) => <option key={p.id} value={p.id}>{p.nom}</option>)}</select></label>
              <label>Elle arrive en<select className="select" value={s.prime_mois} onChange={(e) => { dernier.current = { ...dernier.current, prime_mois: Number(e.target.value) }; setS(dernier.current); noter({ champ: 'prime' }) }}>{MOIS.map((m, i) => <option key={m} value={i + 1}>{m}</option>)}</select></label>
              {P.some((p) => p.ferme) && <label>L'argent libre chaque mois va dans<select className="select" value={s.reste_poche || ''} onChange={(e) => regler('reste_poche', e.target.value || null)}><option value="">Aucune poche</option>{P.filter((p) => p.ferme).map((p) => <option key={p.id} value={p.id}>{p.nom}</option>)}</select></label>}
            </div>
          </section>
        </div>
        <div className="stack">
          {P.map((p, i) => <section key={p.id} className="card" aria-label={p.nom}>
            <div className="spread"><b className="projet-nom"><i style={{ background: couleur(p) }} />{p.nom}</b>
              <label className="radio"><input type="checkbox" checked={!p.pause} onChange={(e) => poche(p.id, 'pause', !e.target.checked)} />Compter</label></div>
            {!p.pause && <>
              {!p.regle && <p className="muted small">Il manque un montant ou une date à cette poche : Braquet propose un point de départ, à toi de régler.</p>}
              <Jauge id={`c-${p.id}`} label="Montant visé" v={p.cible} b={lim[p.id].cible} set={(v) => v > 0 && poche(p.id, 'cible', v)} />
              <Jauge id={`m-${p.id}`} label="Date visée" v={p.mois} b={lim[p.id].mois} texte={`${quand(s, p.mois)}, dans ${duree(p.mois)}`} set={(v) => poche(p.id, 'mois', v)} />
              <Jauge id={`v-${p.id}`} label="Versement par mois" v={p.versement} b={lim[p.id].versement} set={(v) => poche(p.id, 'versement', v)} />
              <Resultat s={s} p={p} />
              {!p.ferme && <><label className="radio"><input type="checkbox" checked={!!p.tous_les} onChange={(e) => poche(p.id, 'tous_les', e.target.checked ? Math.max(12, p.mois) : null)} />Cette dépense revient</label>
                {p.tous_les && <><Jauge id={`r-${p.id}`} label="Elle revient" v={p.tous_les} b={[6, 180, 6]} texte={`tous les ${duree(p.tous_les)}`} set={(v) => poche(p.id, 'tous_les', v)} />
                  <p className="muted small">Après chaque achat, la poche repart de zéro : {fmtEur(p.suite)} par mois ensuite.</p></>}</>}
              <Plus titre={`Déjà ${fmtEur(p.debut)} de côté, ${fmtPct(p.taux, false)} par an`}>
                <div className="champs">
                  {p.taux_auto ? <p className="muted small">Rendement calculé avec la part en Bourse que tu as choisie pour ce projet.</p>
                    : <label>Rendement supposé par an, en %<Exact id={`t-${p.id}`} label="Rendement" v={p.taux} dec={2} max={15} set={(v) => poche(p.id, 'taux', v)} /></label>}
                </div>
                <label className="radio"><input type="checkbox" checked={p.ferme} onChange={(e) => poche(p.id, 'ferme', e.target.checked)} />Garder la date : changer le versement change le montant</label>
                <div className="row"><button className="btn" disabled={i === 0} onClick={() => deplacer(i, -1)}>Servir plus tôt</button><button className="btn" disabled={i === P.length - 1} onClick={() => deplacer(i, 1)}>Servir plus tard</button></div>
                <p className="muted small" style={{ marginBottom: 0 }}>Pour changer ce que tu as déjà de côté, ouvre la poche dans <Link to="/objectifs" className="sec-link">Mes projets</Link>.</p>
              </Plus></>}
          </section>)}
        </div>
      </div>
      <div className="stack" style={{ marginTop: 28 }}><Repli titre="Comment c'est calculé" texte="Les hypothèses, et leurs limites">
        <p style={{ marginTop: 0 }}>La première poche de la liste est servie d'abord. Une poche en retard récupère ensuite l'argent que les autres n'utilisent plus.</p>
        <p style={{ marginBottom: 0 }}>Les rendements sont des hypothèses fixes, sans garantie : la Bourse peut baisser. Les impôts sur les gains ne sont pas déduits. « Au niveau des prix actuels » retire 2 % d'inflation par an. C'est un calcul, pas un conseil.</p></Repli></div>
    </>
  )
}

const Titre = () => <div className="topbar"><h1>Régler mes projets</h1><Link to="/objectifs" className="btn">Retour à mes projets</Link></div>
const couleur = (p) => colorOf('poche', `projet-${p.id}`, p)

function Jauge({ id, label, v, b, set, texte }) {
  const [min, max0, pas] = b, max = Math.max(max0, v)
  const borne = (x) => Math.min(max, Math.max(min, x))
  const pasA = (d) => set(borne(Math.round(((d > 0 ? Math.floor(v / pas + 1e-6) : Math.ceil(v / pas - 1e-6)) + d) * pas)))
  return (
    <div className="reglage">
      <div className="spread"><label htmlFor={id}>{label}</label>{texte ? <b className="num">{texte}</b> : <span className="exact"><Exact id={`${id}-n`} label={`${label}, valeur exacte`} v={v} set={set} /> €</span>}</div>
      <div className="piste"><button type="button" className="icon-btn" aria-label={`Moins : ${label}`} disabled={v <= min} onClick={() => pasA(-1)}>−</button>
        <input id={id} type="range" min={min} max={max} step={pas} value={v} aria-valuetext={texte || fmtEur(v)} onChange={(e) => set(Number(e.target.value))} />
        <button type="button" className="icon-btn" aria-label={`Plus : ${label}`} disabled={v >= max} onClick={() => pasA(1)}>+</button></div>
    </div>
  )
}

// Saisie exacte : le texte tapé reste tel quel tant que le champ est actif
function Exact({ id, label, v, set, dec = 0, max = 1e7 }) {
  const [txt, setTxt] = useState(null)
  if (isDiscret() && !dec) return <b className="num">•••</b>
  return <input id={id} className="input num" inputMode="decimal" aria-label={label} value={txt ?? (dec ? String(v).replace('.', ',') : Math.round(v).toLocaleString('fr-FR'))}
    onFocus={(e) => e.target.select()} onBlur={() => setTxt(null)}
    onChange={(e) => { setTxt(e.target.value); const x = nombre(e.target.value); if (e.target.value.trim() && Number.isFinite(x) && x >= 0 && x <= max) set(x) }} />
}

function Resultat({ s, p }) {
  const b = p.bilan
  if (!b) return null
  let titre, texte = ''
  if (p.ferme) {
    titre = b.tenu ? 'Objectif tenu.' : `Il manquerait ${fmtEur(b.manque)}.`
    texte = `Avec l'argent vraiment disponible : environ ${fmtEur(Math.round(b.obtenu / 100) * 100)} à cette date, soit ${fmtEur(Math.round(b.obtenu_reel / 100) * 100)} au niveau des prix actuels.`
  } else if (!b.atteint) {
    titre = 'Pas atteint en 50 ans.'; texte = 'Baisse le montant, ou augmente ce que tu peux mettre de côté.'
  } else if (b.tenu) {
    titre = 'Tenu à la date visée.'; texte = b.retard_rattrape ? 'En retard au début, puis rattrapé avec l\'argent libéré par les autres poches.' : ''
  } else {
    titre = `${duree(b.atteint - p.mois)} de retard.`; texte = `Avec l'argent vraiment disponible, tu y arrives en ${quand(s, b.atteint)}.`
  }
  return <div className="controle" style={{ marginTop: 10 }}><span className={'verdict ' + (b.tenu ? 'ok' : 'non')} aria-hidden="true">{b.tenu ? '✓' : '!'}</span><span><b>{titre}</b>{texte && <small>{texte}</small>}</span></div>
}

function Plus({ titre, children }) {
  return <details><summary>{titre}</summary>{children}</details>
}

function Escalier({ s }) {
  const ref = useRef(null)
  const [W, setW] = useState(340)
  useEffect(() => { const o = new ResizeObserver(([e]) => setW(Math.max(200, e.contentRect.width))); o.observe(ref.current); return () => o.disconnect() }, [])
  const H = 240, bas = 24, haut = 26, cap = Math.max(0, s.capacite), nom = Object.fromEntries(s.poches.map((p) => [p.id, p]))
  const fins = s.poches.filter((p) => !p.pause && !p.ferme).map((p) => p.mois), T = Math.ceil(Math.max(24, ...fins) * 1.1)
  const M = Math.max(cap, 100, ...s.phases.map((f) => f.total)) * 1.08
  const x = (m) => Math.min(m, T) / T * W, y = (v) => H - bas - v / M * (H - bas - haut)
  const an = T / 12, pas = an > 28 ? 10 : an > 14 ? 4 : an > 7 ? 2 : 1, annees = []
  for (let a = s.annee + 1; (a - s.annee) * 12 - s.mois_actuel + 1 < T; a += pas) annees.push([a, x((a - s.annee) * 12 - s.mois_actuel + 1)])
  return (
    <figure ref={ref} style={{ margin: '12px 0' }}>
      <svg width={W} height={H} role="img" aria-label={`Versements demandés dans le temps, pour ${fmtEur(cap)} possibles par mois`} style={{ display: 'block' }}>
        {s.phases.filter((f) => f.de < T).map((f) => {
          let bas0 = 0; const X = x(f.de), w = Math.max(1, x(f.a) - X - 1)
          return <g key={f.a}>{f.parts.map((q) => { const h = <rect key={q.id} x={X} y={y(bas0 + q.montant)} width={w} height={Math.max(0, y(bas0) - y(bas0 + q.montant) - 1)} fill={couleur(nom[q.id])}><title>{`${nom[q.id].nom} : ${fmtEur(q.montant)}`}</title></rect>; bas0 += q.montant; return h })}
            {f.total > cap + 0.5 && <rect x={X + 1} y={y(f.total)} width={Math.max(1, w - 2)} height={y(cap) - y(f.total)} fill="var(--page)" fillOpacity="0.45" stroke="var(--warning)" strokeWidth="2" strokeDasharray="5 4" />}</g>
        })}
        <line x1="0" x2={W} y1={y(cap)} y2={y(cap)} stroke="var(--text)" strokeWidth="2" />
        <text x={W} y={y(cap) - 8} textAnchor="end" fill="var(--text)" stroke="var(--surface)" strokeWidth="4" paintOrder="stroke" fontSize="13" fontWeight="650">{fmtEur(cap)} possibles</text>
        <line x1="0" x2={W} y1={H - bas} y2={H - bas} stroke="var(--axis)" />
        {annees.filter(([, X]) => X < W - 30).map(([a, X]) => <g key={a}><line x1={X} x2={X} y1={H - bas} y2={H - bas + 5} stroke="var(--axis)" /><text x={X + 3} y={H - 6} fill="var(--text-2)" fontSize="12">{a}</text></g>)}
      </svg>
      <figcaption className="legend">{s.poches.filter((p) => !p.pause).map((p) => <span key={p.id}><span className="cle" style={{ background: couleur(p) }} />{p.nom}</span>)}{s.phases.some((f) => f.total > cap + 0.5) && <span><span className="cle" style={{ border: '2px dashed var(--warning)' }} />Au-dessus de tes moyens</span>}</figcaption>
    </figure>
  )
}
