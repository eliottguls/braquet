# Braquet

App locale de suivi de patrimoine, alimentée par un classeur Excel. Le braquet, c'est le rapport qui fait aller plus loin à effort égal : ici, l'épargne qui travaille.

App locale de suivi de patrimoine, inspirée de Finary : synthèse, comptes, positions consolidées, objectifs par poche, performance comparée à un indice. Elle se nourrit d'un classeur Excel et tourne sur ton PC, sans compte en ligne. Seuls les tickers partent sur Internet, pour récupérer les cours (Yahoo Finance).

**Démo en ligne** (données fictives) : https://eliottguls.github.io/braquet/

## Lancer l'app (Windows)

1. Installe [Python 3.11 ou plus récent](https://www.python.org/downloads/) en cochant **Add python.exe to PATH**.
2. Double-clique sur `start.bat`. Au premier lancement, il installe les dépendances (une minute), puis ouvre http://127.0.0.1:8765.
3. Dans **Import Excel**, dépose ton classeur ou colle son chemin pour le réimporter ensuite en un clic.

Pour arrêter l'app, ferme la fenêtre noire. Sur macOS ou Linux : `./start.sh`.

## Le classeur Excel

Le modèle est dans `templates/Braquet - import.xlsx` (aussi téléchargeable depuis l'écran Import). L'onglet **Lisez-moi** explique chaque onglet. L'essentiel :

| Onglet | Une ligne = |
| --- | --- |
| Comptes | un compte (id_compte, type, poche…) |
| Opérations | un versement, achat, vente, dividende… sur un compte investi |
| Soldes | le solde d'un livret ou d'un compte courant à une date |
| Supports | un titre ou un fonds, avec son ticker Yahoo (ex. `CW8.PA`) |
| Valeurs_manuelles | la valeur d'un fonds non coté ou d'un compte lue sur un relevé |
| Objectifs | un objectif par poche |
| Crédits | un prêt amortissable |
| Mouvements | une ligne du relevé du compte courant (date, libellé, montant signé) |
| Règles | un mot-clé du libellé et la catégorie qu'il donne |
| Allocation_cible | la part visée pour une classe d'actifs (facultatif, total 100 %) |
| Hypothèses | les paramètres (dépenses, rendements, indice de référence…) |

### Sur ton téléphone (Tailscale)

L'app reste à l'écoute de ton PC seulement (127.0.0.1). Pour l'ouvrir depuis ton téléphone sans rien exposer sur internet :

1. Installe [Tailscale](https://tailscale.com/download) sur ton PC et sur ton téléphone, avec le même compte (gratuit pour un usage perso).
2. Double-clique sur `telephone.bat`, une seule fois : il lance `tailscale serve --bg 8765`. La première fois, Tailscale donne un lien pour activer le HTTPS.
3. L'écran Import affiche l'adresse `https://<ton-pc>.<ton-tailnet>.ts.net/` et un QR code à scanner ; ajoute la page à l'écran d'accueil du téléphone.

Le PC doit être allumé avec Braquet lancé : `demarrage-auto.bat` le lance en arrière-plan à chaque ouverture de session (`demarrage-auto.bat retirer` pour l'enlever). Le nom de ton PC apparaît dans les journaux publics de certificats HTTPS : choisis un nom neutre dans Tailscale.

### Relevés CSV

Plutôt que de recopier tes opérations, exporte-les en CSV depuis l'espace client de ta banque ou de ton courtier et ajoute-les depuis l'écran Import (ou dépose-les toi-même) :

```
Braquet - import.xlsx
Relevés/
  COURANT/   relevé de compte courant : date, libellé, montant (ou débit et crédit) → Budget
  PEA/       historique du courtier : date, opération, ISIN, quantité, cours, frais → Opérations
```

Le nom du sous-dossier est l'`id_compte`. Les formats français courants sont reconnus (séparateur `;`, virgule décimale, Windows-1252, lignes d'en-tête avant le tableau, colonnes Débit et Crédit). Des exports qui se recouvrent ne créent pas de doublon. La catégorie donnée par la banque sert quand aucune de tes Règles ne correspond. Un titre inconnu est ajouté aux Supports sans cours automatique : complète son ticker et sa classe.

### Ma banque (Enable Banking)

Braquet peut récupérer tout seul les soldes et les opérations de tes comptes bancaires, en lecture seule, par [Enable Banking](https://enablebanking.com) (agrégateur DSP2 agréé, gratuit en mode restreint pour tes propres comptes) :

1. Crée une appli sur enablebanking.com (service Account Information seulement, adresse de retour `https://eliottguls.github.io/braquet/retour-banque.html`), puis relie-la à tes comptes avec « Activate by linking accounts ».
2. Copie la clé privée `.pem` téléchargée à la création dans le dossier `data` de Braquet. Elle ne doit jamais quitter ton PC.
3. Ouvre l'écran Ma banque (depuis Import), colle l'identifiant de l'appli, choisis ta banque et identifie-toi chez elle.
4. Pour chaque compte, choisis l'`id_compte` où le ranger, puis Synchroniser.

La synchro écrit `Relevés/<id_compte>/banque-….csv` (opérations comptabilisées et soldes) puis réimporte : ces lignes passent par les mêmes contrôles qu'un relevé CSV, sans doublon. Braquet resynchronise au lancement si la dernière synchro a plus de 6 heures. L'accès donné par ta banque dure 90 à 180 jours ; l'écran prévient avant la fin. La page de retour sur GitHub Pages ne fait que renvoyer vers ton PC (127.0.0.1 ou ton adresse Tailscale) : le code passe dans le fragment `#` de l'adresse, que le navigateur n'envoie à aucun serveur, et il ne sert à rien sans ta clé privée.

Un import est refusé tant qu'il reste une erreur, et les données précédentes sont conservées. Réimporter le même fichier ne crée pas de doublon : chaque import remplace toutes les données.

## Ce que l'app calcule

- **Valeur quotidienne** de chaque compte : liquidités + quantités × cours, ou dernier solde saisi.
- **PRU** au coût moyen pondéré, frais d'achat inclus ; plus-values latentes et réalisées.
- **Positions consolidées** : un même ETF sur plusieurs comptes apparaît une fois.
- **Performance** pondérée dans le temps (TWR) et rendement annuel (TRI), comparés à l'indice de `indice_reference`.
- **Performance par classe d'actifs**, et une période (7J, 1M, YTD, 1A, Tout) qui s'applique à tout l'écran.
- **Objectifs** : progression, date estimée, versement et rendement nécessaires, leviers quand un objectif prend du retard.
- **Crédits** : capital restant dû et échéancier.
- **Frais et diversification** : coût des frais sur 30 ans par support et par enveloppe, répartition par zone, secteur et taille.
- **Budget** : chaque mouvement est classé par la première règle dont le mot-clé apparaît dans le libellé (une catégorie saisie à la main l'emporte). Revenus, dépenses, épargne, reste du mois, flux, tendance sur 12 mois et abonnements détectés (même libellé, montant stable, environ tous les mois).
- **Indépendance financière** : 2 000 scénarios de marché (Monte-Carlo) en euros d'aujourd'hui. Le capital visé vaut tes dépenses annuelles divisées par `taux_retrait` (4 % par défaut) ; l'app donne l'année médiane et la probabilité d'y arriver dans 10, 20 et 30 ans.
- **Dividendes** : reçus par mois et par titre, et ceux attendus sur 12 mois (même montant par action que l'an dernier, multiplié par ce que tu détiens aujourd'hui).
- **Rééquilibrage** : écart entre ta répartition et l'onglet Allocation_cible, et où placer le prochain versement sans rien vendre.
- **Fiscalité latente** : impôt estimé si tu vendais tout aujourd'hui, compte par compte (taux 2026 : flat tax 31,4 %, prélèvements sociaux 18,6 %, 17,2 % pour l'assurance-vie).
- **Bilan PDF** : une page à imprimer ou à enregistrer en PDF depuis la Synthèse.
- **Mode discret** : le bouton œil masque tous les montants en euros, les pourcentages restent visibles.

Si tu ne saisis que tes achats, l'app compte automatiquement les versements qui les ont financés. L'abondement est compté comme un gain, pas comme un versement personnel.

## Développement

```bash
# backend (port 8765)
cd backend && python -m uvicorn app.main:app --reload --port 8765
# interface (port 5173, relayée vers l'API)
cd frontend && npm install && npm run dev
# tests du moteur de calcul
cd backend && python -m pytest -q
# jeu de données de démo (fictif)
python tools/make_demo.py data/demo.xlsx
# modèle Excel vierge
python tools/build_template.py
```

La démo en ligne est reconstruite à chaque fusion dans `main` par `.github/workflows/pages.yml` : `tools/export_demo.py` calcule toutes les réponses de l'API sur un jeu de données fictif, puis l'interface est construite en mode démo (`VITE_DEMO=1`) et publiée sur la branche `gh-pages`. Aucune donnée personnelle n'y figure.

`frontend/dist` est livré déjà construit : Node n'est nécessaire que pour modifier l'interface (`npm run build`).

Structure : `backend/app/importer.py` (lecture et contrôles de l'Excel), `db.py` (DuckDB local dans `data/`), `engine.py` (tous les calculs), `prices.py` (cours en ligne), `main.py` (API). Interface React dans `frontend/src`.

Les données personnelles (`data/`) sont exclues du dépôt Git.
