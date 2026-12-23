# Braquet — consignes pour Claude Code

App locale perso de suivi de patrimoine (clone de Finary), alimentée par un classeur Excel. Spec complète : https://claude.ai/artifact/TeT5agWDi91qSgkHhULz5R

## Stack
- Backend : Python 3.11+, FastAPI, DuckDB (fichier `data/patrimoine.duckdb`), pandas, yfinance. Port 8765, écoute sur 127.0.0.1 uniquement.
- Accès téléphone : Tailscale Serve (`telephone.bat`) publie 127.0.0.1:8765 en HTTPS pour les seuls appareils du tailnet ; état dans `app/acces.py` et `/api/acces`. Ne jamais ouvrir l'app sur 0.0.0.0 ni sur internet.
- Frontend : React 18 + Vite + Recharts, JS (pas de TypeScript), CSS dans `frontend/src/styles.css`. Router en hash.
- L'API sert `frontend/dist` : penser à `npm run build` après toute modif de l'interface.

## Commandes
- Tests : `cd backend && python -m pytest -q`
- API : `cd backend && python -m uvicorn app.main:app --reload --port 8765`
- Interface : `cd frontend && npm run dev` (proxy /api vers 8765)
- Démo fictive : `python tools/make_demo.py data/demo.xlsx`

## Conventions
- Toute l'interface et tous les messages sont en français ; formats fr-FR (euros, virgule décimale, JJ/MM/AAAA).
- Les calculs vivent dans `engine.py`, jamais dans le front. Chaque nouveau calcul a un test dans `backend/tests`.
- L'Excel est la source de vérité : un import remplace tout, et rien n'est écrit tant qu'il reste une erreur.
- Montants des Opérations toujours positifs, le type donne le sens. PRU au coût moyen pondéré.
- Thème sombre ardoise (#10171b) avec accent laiton (#d9ae3f) ; police Archivo auto-hébergée (aucune requête vers Google Fonts).
- Une couleur par entité (classe, poche, catégorie) via `colorOf` dans `lib.js`, jamais selon le rang.
- Ne jamais versionner `data/` (données personnelles).

## Prochaines étapes (V2)
Serveur MCP local. Déjà faits : connecteur Enable Banking en lecture seule (`app/banque.py`, écran Ma banque ; la clé .pem reste dans data/, aucun appel de paiement), historique des cours par titre, relevés CSV (dossier Relevés/<id_compte>), scanner de frais, diversification, budget, simulateur Monte-Carlo, dividendes, rééquilibrage, fiscalité latente, bilan PDF, mode discret.
