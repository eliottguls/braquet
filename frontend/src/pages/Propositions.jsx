import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api, useApi, useApp, fmtEur, fmtNum, fmtDate, colorOf, DEMO } from '../lib.js'
import { Choix, Empty, ErrorBox, Repli, Skeleton } from '../components/ui.jsx'
import { ProjetsTabs } from './Objectifs.jsx'

const COUL = { courant: '#6f6f6f', livrets: '#5cc9b5', fonds_euros: '#e8b94f', obligations: '#ab98f2', actions: '#f1c086', paris: '#f0946c', scpi: '#7ccf86', or: '#a8946a', crypto: '#e79ad6' }
const STATUT = { oui: 'Utilisé', option: 'Possible', non: 'Pas retenu', ferme: 'Pas ouvert à toi' }
const pct = (v) => `${fmtNum(v)} %`
const chance = (v) => (v >= 99.5 ? 'plus de 99 %' : v < 0.5 ? 'moins de 1 %' : `${v} %`)
const fmtDuree = (n) => (n % 12 ? `${(n / 12).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} ans` : n === 12 ? 'ans' : `${n / 12} ans`)
const duree = (n) => (n == null ? 'Sans date' : n < 24 ? `Dans ${n} mois` : `Dans ${Math.round(n / 12)} ans`)
const OPTIONS = [['or', 'Or', '5 % pour les objectifs à 8 ans ou plus'], ['scpi', 'Immobilier (SCPI)', '10 % pour les objectifs à 10 ans ou plus'],
  ['paris', 'Paris ciblés', '10 % en Nasdaq, émergents, petites entreprises ou secteurs, à 10 ans ou plus'], ['crypto', 'Cryptomonnaies', '2 % pour les objectifs à 10 ans ou plus']]

function Bascule({ on, onClick, nom, texte }) {
  return <button type="button" className="abo-stop" role="switch" aria-checked={!!on} aria-label={nom} onClick={onClick}>
    <span className="grow">{nom}{texte && <small className="muted">{texte}</small>}</span><i aria-hidden="true" /></button>
}

function Situation({ s, change, occupe }) {
  return (
    <section className="card eco" aria-busy={occupe}><h2>Ma situation</h2>
      <p className="muted">Change une réponse, tout se recalcule. Tes comptes et tes poches ne bougent pas.</p>
      <div style={{ marginTop: 12 }}>
        <Bascule on={s.rattache} nom="Rattaché aux impôts de mes parents" texte="Ferme le LDDS et limite le PEA à 20 000 €" onClick={() => change({ rattache: !s.rattache })} />
        <Bascule on={s.lep} nom="J'ai droit au LEP" texte="Revenu fiscal sous 23 028 € pour une personne seule en 2026" onClick={() => change({ lep: !s.lep })} />
      </div>
      <small className="muted eco-choix">Ma tranche d'impôt</small>
      <Choix label="Ma tranche d'impôt" options={[0, 11, 30, 41, 45].map((t) => [t, `${t} %`])} value={s.tranche} onChange={(tranche) => change({ tranche })} />
      <small className="muted eco-choix">Réserve de sécurité, en mois de dépenses</small>
      <Choix label="Réserve de sécurité" options={[3, 6, 9, 12].map((m) => [m, `${m} mois`])} value={s.mois_securite} onChange={(mois_securite) => change({ mois_securite })} />
    </section>)
}

function Options({ s, change }) {
  return (
    <section className="card eco"><h2>Élargir le mélange</h2>
      <p className="muted" style={{ marginBottom: 12 }}>Ajoute un placement pour voir ce qu'il change.</p>
      {OPTIONS.map(([k, nom, texte]) => <Bascule key={k} on={s[k]} nom={nom} texte={texte} onClick={() => change({ [k]: !s[k] })} />)}
      {s.or && <><small className="muted eco-choix">Sous quelle forme, l'or ?</small>
        <Choix label="Forme de l'or" options={[[false, 'En Bourse'], [true, 'Pièces, lingots']]} value={s.or_physique} onChange={(or_physique) => change({ or_physique })} />
        {s.or_physique && <p className="muted">Une pièce coûte plusieurs centaines d'euros : mets l'argent de côté jusqu'à pouvoir en acheter une entière.</p>}</>}
    </section>)
}

function Objectif({ p }) {
  const r = p.resultat
  return (
    <details className="ligne">
      <summary><span className="grow"><b className="projet-nom"><i style={{ background: colorOf('poche', `projet-${p.id}`, { couleur: p.couleur }) }} />{p.nom}</b>
        <small>{pct(p.part_actions)} en Bourse{r?.chance != null && !p.fait && `, atteint dans ${chance(r.chance)} des cas`}</small></span>
      <span className="num">{p.ajout >= 1 && <b>{fmtEur(p.ajout)}</b>}{p.versement >= 1 ? <small>{p.ajout >= 1 && 'puis '}{fmtEur(p.versement)} par mois</small> : p.ajout < 1 && <small>Rien</small>}</span></summary>
      <p className="muted">{p.cible && `${fmtEur(p.cible)}. `}{duree(p.mois)}{p.date && `, ${fmtDate(p.date, { month: 'long', year: 'numeric' })}`}{p.tous_les && `, puis tous les ${fmtDuree(p.tous_les)}`}.{p.deja > 0 && ` Déjà placé : ${fmtEur(p.deja)}.`}</p>
      <p>{p.pourquoi}</p>
      {r && !p.fait && r.p90 - r.p10 > 1 && <p>Entre {fmtEur(r.p10)} et {fmtEur(r.p90)} dans 8 cas sur 10{p.mois >= 120 && <>, et {fmtEur(r.aujourdhui)} d'aujourd'hui au milieu, après une inflation de 2 % par an</>}.</p>}
      {p.manque >= 1 && <p className="muted">Il manque {fmtEur(p.manque)} par mois pour y arriver 8 fois sur 10.</p>}
    </details>)
}

export default function Propositions() {
  const { status } = useApp()
  const { data, error } = useApi('/api/propositions')
  const [groupe, setGroupe] = useState(null)
  const [repris, setRepris] = useState(null) // scénario repris pendant cette visite
  const [sur, setSur] = useState(false)
  const [maj, setMaj] = useState(null) // réponse après un changement de situation
  const [profil, setProfil] = useState('equilibre')
  const [occupe, setOccupe] = useState(false)
  const [err, setErr] = useState(null)
  const top = <div className="topbar"><h1>Projets</h1><ProjetsTabs /></div>
  if (status && !status.donnees) return <>{top}<Empty /></>
  const d = maj || data
  if (!d) return <>{top}{error ? <ErrorBox error={error} /> : <Skeleton hero />}</>
  if (d.vide) return <>{top}<div className="card empty"><h2>Commence par un objectif</h2><p className="muted">Crée au moins une poche, avec un montant et une date. Braquet construira des scénarios autour.</p><Link to="/objectifs" className="btn primary">Créer un objectif</Link></div></>
  const change = async (x) => {
    if (occupe) return
    setOccupe(true); setErr(null)
    try { setMaj(await api('/api/propositions', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...d.situation, ...x }) })) } catch (e) { setErr(e) } finally { setOccupe(false) }
  }
  const ecrire = async (url, body, nom) => {
    if (occupe) return
    setOccupe(true); setErr(null); setSur(false)
    try {
      await api(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
      setMaj(await api('/api/propositions')); setRepris(nom)
    } catch (e) { setErr(e) } finally { setOccupe(false) }
  }
  const s = d.scenarios.find((x) => x.id === profil), R = d.recettes
  const bourse = (x) => x.classes.filter((c) => c.id === 'actions' || c.id === 'paris').reduce((a, c) => a + c.part, 0)
  const longue = (x) => x.poches.reduce((a, p) => ((p.mois || 0) > (a?.mois || 0) ? p : a), null)
  const groupes = [...new Set(d.catalogue.map((c) => c.groupe))]
  return (
    <>{top}
      <div className="stack">
        <div>
          <p style={{ margin: '0 0 14px' }}>Trois façons de placer ton argent, calculées sur tes comptes et tes projets. Touche-en une pour voir le détail. Ce sont des simulations, pas un conseil en investissement.</p>
          <div className="scen" role="radiogroup" aria-label="Scénario">{d.scenarios.map((x) => { const l = longue(x); return (
            <button key={x.id} type="button" role="radio" aria-checked={x.id === profil} onClick={() => { setProfil(x.id); setSur(false) }}><b>{x.nom}</b>
              <small>En Bourse</small><span>{bourse(x)} %</span>
              <small>Mauvaise période</small><span>−{fmtEur(x.perte)}</span>
              {l?.resultat && <><small>{l.nom}, au milieu</small><span>{fmtEur(l.resultat.aujourdhui)}</span></>}</button>) })}</div>
          <p className="muted small" style={{ margin: '10px 0 0' }}>{s.texte} Mauvaise période : ce que tu pourrais perdre, au moins pour un temps. Au milieu : une fois sur deux, tu aurais moins, en euros d'aujourd'hui.</p>
          <ErrorBox error={err} />
        </div>

        <div className="grid2 eco-grille">
          <section className="card eco"><h2>Maintenant</h2>
            {s.mouvements.length ? <dl className="facts">{s.mouvements.map((m) => <div key={m.compte}><dt>{m.compte}</dt><dd className="num">{m.montant > 0 ? '+' : '−'}{fmtEur(Math.abs(m.montant))}</dd></div>)}</dl> : <p>Rien ne bouge : ton argent est déjà réparti ainsi.</p>}
            <p className="muted">Il resterait {fmtEur(s.securite.montant)} de réserve{s.proches > 0 && <> et {fmtEur(s.proches)} pour tes projets en cours</>}. L'argent déjà en Bourse n'est pas vendu.</p></section>
          <section className="card eco"><h2>Puis chaque mois</h2>
            {s.chaque_mois.length ? <dl className="facts">{s.chaque_mois.filter((m) => m.montant >= 1).map((m) => <div key={m.compte + m.classe}><dt><span className="cle" style={{ background: COUL[m.classe] }} />{m.compte}<small>{m.nom}</small></dt><dd className="num">{fmtEur(m.montant)}</dd></div>)}</dl> : <p>Rien à verser.</p>}
            <p className="muted">Sur {fmtEur(s.capacite)} que tu peux mettre de côté.{s.pea_mois != null && s.pea_mois < 60 && <> Ton PEA serait plein dans {s.pea_mois} mois environ : ensuite, l'assurance-vie prend le relais.</>}</p></section>
          <section className="card eco"><h2>Pour chaque projet</h2>
            <p className="muted" style={{ marginBottom: 10 }}>Touche un projet pour savoir pourquoi.</p>
            {s.poches.map((p) => <Objectif key={p.id} p={p} />)}</section>
          <section className="card eco"><h2>Ton argent, réparti</h2>
            <div className="split" role="img" aria-label={s.classes.map((c) => `${c.nom} ${c.part} %`).join(', ')} style={{ margin: '14px 0 6px' }}>{s.classes.map((c) => <i key={c.id} style={{ flex: Math.max(c.montant, 1), background: COUL[c.id] }} />)}</div>
            <dl className="facts">{s.classes.map((c) => <div key={c.id}><dt><span className="cle" style={{ background: COUL[c.id] }} />{c.nom}</dt><dd className="num">{fmtEur(c.montant)} <span className="muted">{c.part} %</span></dd></div>)}</dl></section>
        </div>

        {!DEMO && <section className="card eco" aria-live="polite" aria-busy={occupe}>
          {repris ? <><h2>{repris === 'annule' ? 'C\'est annulé' : `${repris} est repris dans tes projets`}</h2>
            <p>{repris === 'annule' ? 'Tes projets sont revenus comme avant.' : 'Tes projets suivent maintenant ces montants. Fais les virements toi-même, à ta banque.'}</p></>
            : <><h2>Suivre {s.nom} dans tes projets ?</h2>
              <p className="muted">Braquet y recopie l'argent réservé, le versement par mois et la part en Bourse. Tes montants visés et tes dates ne changent pas, et aucun argent ne bouge.</p></>}
          <div className="row" style={{ marginTop: 14 }}>
            {repris && repris !== 'annule' ? <Link to="/objectifs" className="btn primary">Voir mes projets</Link>
              : sur ? <><button className="btn primary" onClick={() => ecrire('/api/propositions/reprendre', { profil }, s.nom)}>Oui, remplacer mes réglages</button><button className="btn" onClick={() => setSur(false)}>Garder les miens</button></>
                : <button className="btn primary" onClick={() => setSur(true)}>Reprendre {s.nom}</button>}
            {d.annulable && !sur && <button className="btn" onClick={() => ecrire('/api/propositions/annuler', {}, 'annule')}>Revenir à mes réglages d'avant</button>}</div>
        </section>}

        {!DEMO && <Repli titre="Affiner avec ma situation" texte={`${d.situation.rattache ? 'Rattaché à mes parents' : 'Seul aux impôts'}, LEP ${d.situation.lep ? 'oui' : 'non'}, tranche ${d.situation.tranche} %, réserve de ${d.situation.mois_securite} mois`}>
          <div className="grid2 eco-grille"><Situation s={d.situation} change={change} occupe={occupe} /><Options s={d.situation} change={change} /></div></Repli>}

        {R && <Repli titre="Comparer avec des répartitions connues" texte={`${R.liste.length} mélanges vus dans tes vidéos et des livres`}>
          <p style={{ margin: '0 0 12px' }}>Appliquées à ta poche {R.poche} : {fmtEur(R.depart)} au départ et {fmtEur(R.versement)} par mois pendant {R.annees} ans.</p>
          {R.liste.map((m) => <div key={m.nom} className="revue"><b>{m.nom}</b> <span className="muted">{m.origine}</span>
            <div className="split" role="img" aria-label={m.parts.map((x) => `${x.nom} ${pct(x.part)}`).join(', ')} style={{ margin: '10px 0 8px' }}>{m.parts.map((x) => <i key={x.id} style={{ flex: x.part, background: COUL[x.id] }} />)}</div>
            <small className="muted recette">{m.parts.map((x) => `${pct(x.part)} ${x.nom}`).join(', ')}</small>
            <div className="trio"><span><small>Baisse possible</small>−{m.chute} %</span><span><small>Mauvais cas</small>{fmtEur(m.mauvais)}</span><span><small>Au milieu</small>{fmtEur(m.aujourdhui)}</span></div></div>)}
          <p className="muted small" style={{ marginBottom: 0 }}>En euros d'aujourd'hui. Mauvais cas : 1 fois sur 10, tu as encore moins. Parts gardées fixes jusqu'au bout.</p></Repli>}

        <Repli titre="Tous les placements passés en revue" texte={`${d.catalogue.length} placements, ${d.catalogue.filter((c) => c.statut === 'oui').length} utilisés`}>
          <select className="select" aria-label="Famille de placements" style={{ width: '100%', marginBottom: 8 }} value={groupe || groupes[0]} onChange={(e) => setGroupe(e.target.value)}>{groupes.map((g) => <option key={g}>{g}</option>)}</select>
          {d.catalogue.filter((c) => c.groupe === (groupe || groupes[0])).map((c) => <div key={c.nom} className="revue"><div className="eco-haut"><b>{c.nom}</b><span className={'statut ' + c.statut}>{STATUT[c.statut]}</span></div>
            <p>{c.texte}</p><small className="muted">{c.source ? <a href={c.source} target="_blank" rel="noreferrer">{c.repere}</a> : c.repere}</small></div>)}
        </Repli>

        <Repli titre="Les règles et leurs limites" texte="Ce que Braquet applique, et ce qu'il suppose">
          <ol className="choix"><li>Une réserve de sécurité, dont un mois de dépenses sur le compte courant.</li><li>Tes projets en cours.</li><li>Tes objectifs, du plus proche au plus lointain. Les livrets se remplissent d'abord, puis l'assurance-vie.</li>
            <li>La Bourse selon les années restantes. {d.scenarios.map((x) => `${x.nom} : ${d.profils[x.id].map((q) => `${q.part} % à ${q.annees} ans`).join(', ')}`).join('. ')}. Entre deux, la part suit une ligne droite.</li><li>Le reste de ton épargne va à l'objectif le plus lointain.</li></ol>
          <div className="table-wrap" style={{ marginTop: 12 }}><table className="data serre"><thead><tr><th>Hypothèse</th><th className="r">Gain par an</th><th className="r">Amplitude</th><th className="r">Mauvaise période</th></tr></thead>
            <tbody>{d.hypotheses.map((h) => <tr key={h.nom}><td>{h.nom}</td><td className="r num">{pct(h.rendement)}</td><td className="r num">{h.volatilite ? pct(h.volatilite) : '—'}</td><td className="r num">{d.chutes.find((c) => c.nom === h.nom) ? `−${d.chutes.find((c) => c.nom === h.nom).part} %` : '—'}</td></tr>)}</tbody></table></div>
          <p>Ce sont des suppositions, pas des promesses ni un conseil en investissement : la réalité peut être pire que toutes les simulations. L'impôt à la sortie n'est pas retiré. L'argent qui se libère quand un objectif est atteint n'est pas compté.</p>
          <p style={{ marginBottom: 0 }}>Taux, plafonds et impôts vérifiés le {fmtDate(d.a_jour)}. Pour une décision importante, un conseiller agréé peut regarder ta situation entière.</p>
        </Repli>
      </div>
    </>)
}
