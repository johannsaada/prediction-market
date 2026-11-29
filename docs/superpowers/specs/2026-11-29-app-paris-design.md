# Site des paris : design

Date : 29 novembre 2026. Statut : à relire par l'utilisateur.

## But

Voir soi-même, sans rien demander, les résultats des paris : par version, nuit, sport, ligue, type de pari et tranche de prix. Avec le nombre de paris, le % gagnés, le prix payé, le gain ou la perte.

Le site s'ouvre seulement sur le PC, dans le navigateur. Le téléphone reçoit à part un résumé court par Telegram (hors de ce document).

## Ce qui est hors du périmètre

- Placer des paris ou changer un modèle depuis le site. Le site ne fait que lire.
- Un accès depuis le téléphone ou depuis internet.
- Un compte, un mot de passe, plusieurs utilisateurs.

## Versions montrées

v4 (référence), v7, v8, v9, v9.6, v9.7. Les autres (v2, v3, v5, v6, v9.5, v9.8, ancienne v8) ne sont pas montrées. Leurs paris restent dans la base.

## Vue d'ensemble

```
GitHub Actions (chaque run)            PC
  markets.db  ──► bets.db.gz  ──►  site.cmd ──► serveur Python local ──► navigateur
  (release "db")  (quelques Mo)     (télécharge si plus récent,          http://127.0.0.1:8765
                                     puis toutes les 15 min)
```

Trois parties, chacune avec un seul rôle :

1. **`app/analysis/bets.py`** : la source unique des paris réglés. Le rapport du matin, le site et le résumé Telegram l'utilisent tous. Les chiffres sont donc les mêmes partout.
2. **`scripts/export_bets.py`** : lancé à chaque run GitHub. Il écrit `bets.db`, une petite base avec seulement les paris des versions montrées, compressée en `bets.db.gz` et ajoutée à la release `db`.
3. **`site/`** : le serveur local (`site/server.py`) et la page (`site/index.html`, `site/app.js`, `site/style.css`).

## 1. La source des paris (`app/analysis/bets.py`)

Une fonction `load_bets(conn, strategies)` rend une ligne par pari :

| Champ | Sens |
|---|---|
| `version` | v4, v7, v8, v9, v9.6, v9.7 (depuis la stratégie : `sports_v4` → v4) |
| `night` | nuit du pari, même règle que `night_of` (heure UTC moins 6 h) |
| `sport` | Basket (nba, cbb, cwbb), Football US (nfl, cfb), Hockey (nhl), Foot (le reste) |
| `league` | code de la ligue (préfixe de `event_slug`) et nom lisible (`LEAGUES`) |
| `market_type` | type de pari (`spreads`, `totals`, `soccer_exact_score`…) |
| `match`, `outcome` | le match et le côté joué, en clair |
| `price` | prix payé par contrat (`cost / contracts`), en cents |
| `band` | tranche de prix : 0-10, 10-30, 30-50, 50-70, 70 c et plus |
| `stake`, `pnl` | mise et gain/perte en $ |
| `status` | `gagné`, `perdu`, `en cours`, `annulé`, `carnet vide` |
| `minutes_before` | minutes entre la prise du pari et le début du match |
| `full_10` | les 10 $ étaient en vente au prix affiché (`ask_size >= stake / cost`) |

Règles, les mêmes que `sports_report` aujourd'hui :

- **annulé** : match annulé, remboursé 50/50 (`0 < payout < contracts`). Hors des calculs.
- **carnet vide** : le prix demandé dépasse notre probabilité de plus de 25 c (`NO_SELLER`). Hors des calculs.
- **v8** : seulement les paris où les 10 $ étaient en vente (`full_10`). Les autres sont hors des calculs.

`sports_report` est modifié pour utiliser `load_bets`, sans changer ses chiffres. Test : mêmes chiffres qu'avant, nuit du 28 novembre.

## 2. Le petit fichier des paris (`scripts/export_bets.py`)

- Lit `markets.db`, appelle `load_bets` pour les 6 versions, écrit `bets.db` (une table `bets`, les champs ci-dessus) et une table `meta` (heure des données, heure du dernier rapport du matin).
- Le workflow `paris.yml` le lance à chaque run, après les paris, et envoie `bets.db.gz` dans la release `db`, avec les mêmes essais répétés que `markets.db.gz`.
- Un échec de cet envoi ne fait pas échouer le run : la base principale passe avant.

Les résultats (gagné ou perdu) arrivent avec le run du matin, qui règle les paris. Les runs de chaque heure ajoutent les nouveaux paris de la v8, encore en cours.

## 3. Le serveur local (`site/server.py`)

- Python seul, sans rien installer (`http.server`, `sqlite3`), dans le `.venv` du projet.
- Écoute seulement sur `127.0.0.1:8765`. Lecture seule : la base est ouverte en `mode=ro`.
- Au démarrage, puis toutes les 15 minutes : regarde la date de `bets.db.gz` dans la release (`gh release view`, compte personnel `johannsaada`). S'il est plus récent, il le télécharge dans `data/bets.db` (fichier temporaire, puis remplacement en une fois).
- Si le téléchargement échoue (pas d'internet, GitHub en panne), il garde l'ancien fichier. Le site affiche « données de 09:02 (mise à jour impossible) ».
- Sert la page et une API JSON :
  - `GET /api/meta` : heure des données, versions, nuits, sports, ligues, types, tranches.
  - `GET /api/bets?…filtres` : les paris filtrés, en colonnes (tableau compact).
- Le calcul des regroupements se fait dans le navigateur. Environ 80 000 paris aujourd'hui, environ 15 000 de plus par nuit : ça reste instantané.

`site.cmd` lance le serveur et ouvre le navigateur. Un raccourci sur le bureau pointe vers lui. Si le serveur tourne déjà, il ouvre seulement le navigateur.

## 4. La page

Une seule page, sans rechargement. Tout est en français. Les montants en $, les prix en cents.

**Barre de filtres**, en haut, commune aux 4 onglets, gardée quand on change d'onglet et quand on rouvre le site : versions, nuits (début et fin), sport, ligue, type de pari, tranche de prix. Un bouton « tout effacer ».

**Indicateur** en haut à droite : « données de 09:02 », et un point orange si les données ont plus de 2 heures.

**Les mesures**, les mêmes partout :

| Mesure | Calcul |
|---|---|
| Paris | nombre de paris réglés (les « en cours » à part) |
| % gagnés | paris gagnés / paris réglés |
| Prix moyen | moyenne des prix payés, en cents |
| Avance | % gagnés moins prix moyen, en points. Positif : on bat le marché |
| Misé | somme des mises |
| Gain/perte | en $ et en % du misé |

**Onglet 1, Tableau croisé.** On choisit un ou deux regroupements parmi version, nuit, sport, ligue, type de pari, tranche de prix. Une ligne par groupe, une ligne de total. Tri en cliquant sur une colonne. Gain/perte et avance en vert ou en rouge.

**Onglet 2, Courbe cumulée.** Gain/perte cumulé en $, nuit après nuit, une courbe par version. Case « mêmes nuits seulement » : garde les nuits où toutes les versions choisies ont parié. Survol : la valeur de chaque courbe ce soir-là.

**Onglet 3, Gagnés vs prix.** Par tranche de prix, deux barres côte à côte : % gagnés et prix moyen. Avec le nombre de paris sous chaque tranche, pour ne pas lire trop dans une tranche à 30 paris.

**Onglet 4, Liste des paris.** Un pari par ligne : nuit, heure, version, match, marché, côté, prix, mise, résultat, gain/perte. Recherche libre (équipe, ligue). Tri. Affichage par pages de 100.

**Style.** Moderne, sobre, lisible. Thème clair et thème sombre. Chiffres alignés et lisibles d'un coup d'œil. Graphiques en SVG faits à la main, sans librairie téléchargée. Le design est fait avec le skill design-taste-frontend (règles des écrans d'app), et des captures sont montrées à l'utilisateur pour validation avant de finir.

## Erreurs

- Pas encore de `data/bets.db` et pas d'internet : la page dit « aucune donnée, connecte-toi à internet puis recharge ».
- Filtres sans aucun pari : « aucun pari pour ces filtres », sans tableau vide ni graphique cassé.
- Port 8765 déjà pris par autre chose : `site.cmd` le dit clairement.

## Tests

- `tests/test_bets.py` : `load_bets` sur une petite base de test. Annulés, carnets vides et v8 sans les 10 $ sont exclus. Tranches et sports sont justes.
- Comparaison avec `sports_report` sur la vraie base, nuit du 28 novembre : mêmes paris, mêmes gains/pertes par version.
- `tests/test_export_bets.py` : `bets.db` contient les bons champs et seulement les 6 versions.
- Serveur : `/api/meta` et `/api/bets` répondent sur une base de test, et refusent toute écriture.
- La page est ouverte dans un vrai navigateur, avec captures des 4 onglets.

## Ordre de travail

1. `app/analysis/bets.py` et ses tests. Rien n'est encore branché sur les runs.
2. Le site, sur la base déjà téléchargée sur le PC (`data/markets.db` lu directement tant que `bets.db` n'existe pas).
3. Le soir du 29 novembre au plus tôt, après Chabbat : `sports_report` passe à `load_bets`, et `export_bets` entre dans le workflow, en même temps que les autres changements des runs.
