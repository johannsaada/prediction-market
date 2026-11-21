# Prediction Market Intelligence

Laboratoire de paris virtuels (paper trading) sur Polymarket. Aucun argent réel, aucun wallet, aucun ordre réel.
But : mesurer si un modèle statistique prévoit les résultats sportifs mieux que le marché,
et dans quels segments il est le plus performant (sport, compétition, type de pari).

Sommaire :
1. Règles de l'expérience
2. Tâches quotidiennes
3. Où lire les résultats
4. Les modèles (v2 à v6)
5. Contrôles avant pari
6. Lexique des chiffres
7. Classement et notes
8. Expérience outsiders
9. Installation, scripts, clés API
10. Notes techniques (API)
11. Feuille de route

---

## 1. Règles de l'expérience

- **Paris virtuels uniquement.** Chaque pari fait 10 $ fixe, acheté au prix affiché (meilleur prix de vente), frais Polymarket compris. Exception : la v5 pose un ordre à notre prix (voir la section 4).
- **On parie sur tout.** Chaque marché sportif qu'on sait modéliser reçoit un pari, sur l'issue que le modèle juge la plus probable. Le but est de mesurer le modèle sur tous les marchés, pas de choisir ses paris.
- **Pas d'arbitrage, pas de chasse aux écarts de prix.** C'est un produit de prédiction.
- **Avant match uniquement.** Un marché n'est parié que si le match commence au moins 2 minutes après le lancement.
- **Un lancement le soir, un le matin.** Rien entre les deux, pas de lancement toutes les 15 minutes.
- **Vendredi et chabat.** Rien ne tourne du vendredi soir au samedi soir, et l'ordinateur est éteint. Le vendredi, lancer `daily.cmd evening` dans la journée. Les cotes du matin sont moins précises, et le rapport le signale.
- **Cinq modèles en parallèle** (v2, v3, v4 depuis le 15 novembre, v5 et v6 depuis le 18 novembre), sur les mêmes marchés. Chacun a ses propres paris.
- **Un modèle en place ne change plus.** Une amélioration devient un nouveau modèle (v5, v6…), qui tourne à côté des autres, pour mesurer son effet seul.
- **Exclus des stats :**
  - *Matchs annulés* : le marché est remboursé 50/50. Ce n'est ni une victoire ni une défaite.
  - *Carnets vides* (« Pas de vendeur réel ») : le prix affiché dépasse notre proba de plus de 25 cts. Personne n'achèterait vraiment à ce prix.
- **Paris liés.** Les ~40 paris d'un même match dépendent du même résultat. C'est pourquoi les intervalles se calculent match par match, pas pari par pari.
- **Pas de conclusion sur un petit échantillon.** Il faut au moins 10 matchs par segment (note « ? » sinon). Prouver un vrai avantage de 3 % demande plusieurs centaines de matchs.

---

## 2. Tâches quotidiennes

| Tâche | Heure (Israël) | Commande | Ce qu'elle fait |
|---|---|---|---|
| Matin | 9 h 30 | `daily.cmd morning` | Décide quels ordres v5 ont été servis (vraies ventes Polymarket). Règle les paris de la nuit (gagné, perdu, annulé). Écrit les rapports v5, sport, outsiders, classement et CLV dans `data/reports/`. Met à jour le bilan par sport, le HTML et l'Excel. |
| Soir | 18 h | `daily.cmd evening` | Met à jour les marchés Polymarket. Prend la photo des outsiders. Récupère les cotes et les stats ESPN. Récupère les cotes Pinnacle et les absents (the-odds-api, api-football). Fait les contrôles avant pari. Enregistre les paris v2, v3, v4 et v6, et les ordres v5. Met à jour le HTML. |

### Planification (Windows)

À lancer une seule fois, dans Claude Code (préfixe `!`) ou dans Git Bash :

```bash
MSYS_NO_PATHCONV=1 schtasks /create /tn PM-evening /tr "C:\Users\JohannSaada\game_test\daily.cmd evening" /sc daily /st 18:00 /f
MSYS_NO_PATHCONV=1 schtasks /create /tn PM-morning /tr "C:\Users\JohannSaada\game_test\daily.cmd morning" /sc daily /st 09:30 /f
```

`MSYS_NO_PATHCONV=1` empêche Git Bash de transformer `/create` en chemin de fichier. Dans un terminal Windows classique (cmd ou PowerShell), il faut retirer ce préfixe.

- **Vérifier :** `MSYS_NO_PATHCONV=1 schtasks /query /tn PM-evening` et `MSYS_NO_PATHCONV=1 schtasks /query /tn PM-morning` (sans le préfixe dans cmd ou PowerShell)
- **Lancer tout de suite :** `schtasks /run /tn PM-evening`
- **Supprimer :** `schtasks /delete /tn PM-evening /f`, `schtasks /delete /tn PM-morning /f`
- **Journal :** `data/daily.log`

L'ordinateur doit être allumé, et pas en veille, à ces heures. Une tâche dont l'heure tombe pendant le chabat ou quand l'ordinateur est éteint ne fait rien.

---

## 3. Où lire les résultats

| Fichier | Contenu |
|---|---|
| `data/pronostics.html` | Tous les paris, une carte par match. Filtres : nuit, modèle, compétition, type de pari, recherche d'équipe, avantage. |
| `data/classement.html` | Où on est le plus performant : note par sport, compétition et type de pari (toutes nuits cumulées). |
| `data/bilan.html` | Gagné ou perdu par sport et par compétition depuis le début, nuit par nuit, avec le total général et le cumul. |
| `data/pronostics.xlsx` | Paris v2 sous forme de tableau Excel, avec un résumé par compétition. |
| `data/reports/<date>-sport.txt` | Rapport sport détaillé (v2 et v3, toutes nuits puis nuit par nuit). |
| `data/reports/<date>-outsiders.txt` | Rapport outsiders : taux de victoire par tranche de prix. |
| `data/reports/<date>-classement.txt` | Version texte du classement. |
| `data/reports/<date>-v5.txt` | Ordres v5 : combien ont été servis, en entier, en partie ou pas du tout, nuit par nuit. |
| `data/reports/<date>-clv.txt` | CLV et simulation des ordres à notre prix, par sport, compétition, type de pari et nuit. |
| `data/reports/<date>-resume.md` | Résumé en clair, rédigé sur demande. |

---

## 4. Les modèles

Chaque match devient **une distribution de scores**, à partir de laquelle on lit tous les marchés :
vainqueur, handicap, total, totaux d'équipe, mi-temps, quart-temps, score exact, les deux équipes marquent, premier à marquer.
- Basket et football US : l'écart et le total final suivent une loi normale.
- Foot et hockey : les buts suivent une loi de Poisson. En hockey, une égalité va en prolongation (+1 but, à 50/50).
- Mi-temps et quart-temps : on applique la part du match concernée (exemple : 4e quart-temps en basket = 28 % des points).

### v2 : bookmaker + nos stats (stratégie `sports_all`)
- **70 % cotes DraftKings** (via ESPN), marge du bookmaker retirée.
- **30 % nos stats :**
  - Sports US : points marqués et encaissés de la saison, avantage du terrain, ramenés vers la moyenne en début de saison.
  - Foot des équipes nationales : classement Elo (World Football Elo).
- Elle ne regarde jamais le prix Polymarket.

### v3 : v2 + prix Polymarket (stratégie `sports_v3`)
- **Vainqueur, handicap et total du match :** 40 % v2 + 50 % prix Polymarket (milieu entre l'achat et la vente).
  Ces poids ont été recalés par régression logistique sur la nuit du 12 au 13 novembre. Leur somme (0,9, inférieure à 1) corrige l'excès de confiance de la v2.
- **Périodes, totaux d'équipe et autres marchés :** prix Polymarket seul. La v2 y faisait pire que le hasard.
- **Carnet vide** (écart achat/vente > 10 cts) : v2, rendue un peu moins confiante.
- Les poids sont recalés à la fin de chaque semaine sur l'ensemble des paris.

### v4 : v3 avec les cotes Pinnacle (stratégie `sports_v4`, depuis le 15 novembre)
- Même calcul que la v3, mais la partie bookmaker vient de **Pinnacle**, le bookmaker le plus précis, au lieu de DraftKings.
  - Sport US (NBA, NCAA, NHL, NFL) : the-odds-api.
  - Foot : api-football (y compris Qualifs CAN, CONCACAF, amicaux, Colombie, que the-odds-api ne couvre pas).
- Champ par champ : si Pinnacle ne donne pas le total, par exemple, celui de DraftKings est gardé. Sans Pinnacle, la v4 est égale à la v3.
- La proba « type v2 » calculée avec Pinnacle est enregistrée dans `predictions.p_pin`. La section « Source des cotes » du classement compare les matchs avec et sans Pinnacle.
- Premier essai : Pinnacle et DraftKings sont très proches (0,3 point d'écart en moyenne). La v4 sera donc proche de la v3.

### v5 : v4 achetée à notre prix (stratégie `sports_v5`, depuis le 18 novembre)
- **Mêmes paris que la v4.** Seule la façon d'acheter change : au lieu de payer le prix affiché, on pose un ordre d'achat de 10 $ au meilleur prix d'achat du carnet, gardé jusqu'au début du match. Pas de frais : celui qui attend ne paie pas de frais sur Polymarket.
- **File d'attente.** À 18 h, on note combien de contrats attendent déjà à ce prix (`maker_orders.queue`). Ils sont servis avant nous.
- **Servi ou pas : avec les vraies ventes.** Le lendemain, `scripts.maker_fill` lit toutes les transactions réelles du marché entre notre ordre et le début du match (Data API `/v2/trades`). Comptent : un vendeur de notre issue à notre prix ou moins, ou un acheteur de l'autre issue à 1 − notre prix ou plus (c'est le même ordre vu de l'autre côté). On reçoit ce qui a été échangé au-delà de la file d'attente, jusqu'à nos 10 $.
- **Un peu pessimiste :** ceux qui annulent leur ordre dans la file ne se voient pas, on les compte comme toujours devant nous.
- **Seuls les contrats servis deviennent un pari**, réglé comme les autres. Un ordre servi en partie donne un pari de moins de 10 $.
- Les tailles au meilleur prix d'achat et de vente de chaque marché sont enregistrées dans `predictions.bid_size` et `ask_size`.
- Test sur la nuit du 17 (sans file d'attente, donc optimiste) : 40 % des contrats servis, −0,9 % de gain. La simulation du rapport CLV, basée sur le prix moyen, donnait environ +5 % : elle était trop optimiste.

### v6 : v4 recalée par type de pari (stratégie `sports_v6`, depuis le 18 novembre)
- Même calcul que la v4, acheté au prix affiché comme la v4. Seuls les poids du mélange « notre modèle + prix Polymarket » changent : ils sont recalés pour chaque type de pari (vainqueur, handicap, total, total d'équipe, période, score exact, autres) sur les 23 525 marchés déjà résolus (nuits du 12 au 17 novembre).
- Un total de poids inférieur à 1 corrige l'excès de confiance du modèle.
- Poids trouvés : sur les vainqueurs et les totaux, notre modèle compte pour environ 40 % (0,37 à 0,40) ; sur les handicaps, les périodes, les totaux d'équipe et les scores exacts, presque tout vient du prix Polymarket.
- **Choisi hors échantillon** (`python -m scripts.fit_v6 <première nuit de test>`) : recalé sur les premières nuits, jugé sur les suivantes, pour trois découpages. Des poids par sport et type de pari, ou une correction de biais domicile/plus, apprenaient du bruit et faisaient pire que la v4. Par type de pari seulement, la v6 fait mieux que la v4 les trois fois (Brier 0,1595 contre 0,1598 ; 0,1563 contre 0,1566 ; 0,1431 contre 0,1435) et mieux que le marché sur les carnets serrés deux fois sur trois.
- Le gain est petit, et la v6 ne choisit un autre côté que la v4 que sur 0,7 % des marchés : elle change surtout les probabilités, presque pas les paris. Elle servira surtout pour parier de façon sélective.
- Poids dans `data/v6_weights.json`, fixes. Les recaler (`python -m scripts.fit_v6`) change la v6 : à faire seulement sur décision.
- Premier résultat réel de la v5 (nuit du 18) : 1 % des contrats servis seulement. Pour 88 % des ordres, aucun échange n'a eu lieu à notre prix avant le match : ce n'est pas la file d'attente qui bloque, c'est l'absence de vendeurs.

### v7 : la v6 sur les paris pas chers (stratégie `sports_v7`, depuis le 19 novembre)
- Même pari que la v6, acheté au prix affiché, mais **seulement si l'écart entre prix de vente et prix d'achat de notre côté est de 2 cents ou moins** (`V7_MAX_SPREAD`). Les autres marchés sont sautés.
- Pourquoi : notre modèle ne bat pas le prix Polymarket ; on perd à peu près ce que coûte l'écart (exemple : NBA quart-temps −14 % pour un écart qui coûte −17,5 %). Sur les nuits du 13 au 18, les paris v3 sur carnets à 2 cents ou moins perdaient −3,2 % au lieu de −6,0 %, avec environ 40 % des paris.
- Idée écartée : ne parier que quand notre probabilité dépasse le prix. Ces paris perdaient −25 % (gagnés une fois sur deux, annoncés à 65-75 %) : quand le modèle contredit le marché, c'est le marché qui a raison. Le prix bouge aussi en moyenne contre nos paris entre 18 h et le match (CLV −1,4 ct).
- La v7 limite la casse, elle ne vise pas à gagner. Pistes suivantes : parier juste avant le match, suivre les mouvements de Pinnacle.

### v8 : la v7 prise juste avant le match (stratégie `sports_v8`, depuis le 21 novembre au soir)
- Même règle que la v7 (pari v6, écart de 2 cents ou moins), mais le pari est pris **dans les 75 minutes avant le match**, avec le carnet Polymarket et les cotes Pinnacle du moment. Une prise toutes les heures, jour et nuit : elle joue aussi les matchs de la journée (foot européen), que la prise de 18 h ne voit pas.
- Première définition (20-21 novembre) : toutes les 2 heures, seulement sur les marchés de la prise du soir. Ses paris sont gardés sous `sports_v8_old`, hors des rapports.
- Cotes Pinnacle au mieux : une prise v8 garde assez de crédits the-odds-api pour les prises du soir jusqu'à la fin du mois, et 75 requêtes api-football pour la prise du soir. Sans Pinnacle, la v8 utilise les cotes DraftKings d'ESPN.
- Pourquoi : entre 18 h et le match, le prix bouge contre nous (−1,4 ct en moyenne). Le marché apprend les absents et les compositions ; en pariant plus tard, on les voit aussi.
- Un pari pris après minuit UTC compte dans la nuit d'avant (`night_of`).

### v9 : Polymarket qui se contredit (stratégie `sports_v9`, depuis le 22 novembre)
- Chaque soir à 18 h, match par match. **1.** Le modèle (v2) et Polymarket doivent être d'accord sur le vainqueur, à 2 cents près (`V9_AGREE`), sinon tout le match est sauté. **2.** On regarde les autres paris du match (handicap, total, score exact…). **3.** On parie si le carnet est pas cher (écart de 2 cents ou moins) et si le modèle voit 0 à 6 cents d'avance (`V9_MAX_EDGE`).
- Exemple : le contrat « Lakers gagnent par plus de 5 points » coûte 60 cents (le marché dit 60 chances sur 100), le modèle dit 63 : 3 cents d'avance.
- L'idée : d'accord sur le vainqueur, mais le handicap du même match mal prix, c'est Polymarket qui se contredit.
- Test sur les nuits du 12 au 20 : 2 129 paris (environ 1 sur 14), +1 657 $ (+7,8 %), mais la fourchette à 95 % va de −6 % à +22 % et les seuils ont été choisis sur ces mêmes nuits. Les mêmes paris sans l'accord sur le vainqueur : 0 %. Seules les nuits à venir diront si c'est vrai.

**Nouvelles ligues (21 novembre au soir, toutes les versions) :** grands championnats de foot (Angleterre, Espagne, Italie, Allemagne, France, Pays-Bas, Turquie, Écosse, Belgique, Ligue des champions, Ligue Europa, MLS, Mexique, Brésil, Argentine, Colombie, Chili, Japon), dans `app/sports/espn.py`. Les nuits d'avant ne les contiennent pas. Rugby et tennis : pas encore de modèle.

---

## 5. Contrôles avant pari

Ils tournent automatiquement avant chaque pari. La raison est enregistrée dans `predictions.alert`.

| Contrôle | Effet |
|---|---|
| Le match n'est plus « programmé » sur ESPN (reporté, annulé) | **Bloqué** : pas de pari |
| Les heures de début ESPN et Polymarket diffèrent de plus de 3 h (peut-être pas le même match) | **Bloqué** |
| Notre modèle et un carnet bien rempli (écart ≤ 10 cts) diffèrent de plus de 30 points | **Signalé**, parié quand même |
| Au moins 25 % des marchés d'un match sont en gros désaccord | **Match signalé**, parié quand même |
| Joueurs absents ou incertains (foot, api-football) | **Enregistré** dans `predictions.absents` (« domicile-extérieur »), mesuré à part dans le classement |

Les gros désaccords sont signalés, pas bloqués. Sur les premières nuits, ils ont gagné autant qu'ils ont perdu
(+193 $ sur 18 paris, surtout Bonaire–Cuba). La section « Contrôle avant pari » du classement les mesure à part.
On les bloquera s'ils s'avèrent être des pièges.

---

## 6. Lexique des chiffres

- **Proba :** chance que notre pronostic gagne, selon le modèle.
- **Prix :** coût d'un contrat qui rapporte 1 $ si le pari gagne (0,65 = 65 cts). Le prix se lit aussi comme la proba donnée par le marché.
- **Avantage :** proba du modèle − prix payé, frais compris.
  - Exemple : proba 70 %, prix 0,65 donne +5 cts par contrat en moyenne.
  - 3 cts ou plus veut dire qu'on pense acheter en dessous de la vraie valeur.
  - « ≥ 3 cts » est seulement un filtre d'analyse. On parie quand même sur tout.
- **Gagnés / Prévu / Prix moyen :** taux réel de victoire / ce que prévoyait le modèle / ce qu'on a payé.
  - Prévu > Gagnés : le modèle est trop confiant.
  - Prix moyen > Gagnés : on a payé trop cher, et on perd.
- **Gain / perte :** somme des gains et des pertes, et la même chose en % des mises (rendement).
- **Score de Brier :** moyenne de (proba − résultat)², avec résultat = 1 si gagné, 0 si perdu. Plus il est bas, mieux c'est. Il mesure la justesse des probas.
- **Précision vs marché :** (Brier de Polymarket − notre Brier) / Brier de Polymarket.
  - +2 % = nos probas se trompent 2 % de moins que les prix Polymarket.
  - Positif = meilleur que le marché. +2 à +5 %, c'est déjà bien.
  - Dans le classement, elle est mesurée seulement sur les carnets bien remplis (écart achat/vente ≤ 10 cts). Sur un carnet presque vide, le milieu n'est pas un vrai prix : le battre ne prouve rien (corrigé le 15 novembre, les notes C d'avant étaient trop flatteuses).
- **Intervalle 95 % :** fourchette où se trouve probablement le vrai rendement, une fois la chance retirée. Elle est calculée match par match.
  - Toute la fourchette sous 0 : on perd vraiment.
  - Fourchette qui contient 0 : on ne peut pas encore savoir.
  - Toute la fourchette au-dessus de 0 : avantage prouvé.
- **CLV :** écart entre le dernier prix Polymarket avant le coup d'envoi et le prix au moment du pari (rapport `clv`, depuis le 15 novembre). C'est le meilleur signe d'un vrai avantage, et il est beaucoup moins bruité que le gain/perte.
  - *CLV vs milieu* : dernier prix − milieu du carnet au moment du pari. Positif = le marché est allé dans notre sens. Mesuré sur les carnets bien remplis.
  - *CLV vs payé* : dernier prix − prix payé, frais compris.
  - *Mieux/pire* : part des paris où le dernier prix est au-dessus / en dessous du prix au moment du pari.
- **Ordre à notre prix (simulation) :** au lieu d'acheter au prix affiché, on pose un ordre d'achat au meilleur prix d'achat du moment, sans frais. Il est compté rempli si le prix est ensuite passé en dessous de notre ordre avant le match (historique Polymarket, un point toutes les 10 minutes). La file d'attente est ignorée, donc le taux de remplissage est un peu optimiste. Les ordres remplis sont ceux où le marché est allé contre nous : le gain affiché en tient compte.
- **Frais :** frais Polymarket pour celui qui prend le prix affiché = contrats × taux × p × (1 − p). Celui qui pose l'ordre ne paie rien.

---

## 7. Classement et notes (`data/classement.html`)

Chaque segment (sport, compétition, type de pari, sport × type, contrôle avant pari, source des cotes, absents, nuit) reçoit une note, séparément pour chaque modèle :

| Note | Signification |
|---|---|
| **A** | Gain positif même au bas de l'intervalle 95 % : **avantage prouvé** |
| **B** | Gain positif et plus précis que le marché : **prometteur** |
| **C** | Plus précis que le marché mais gain négatif : bon modèle, prix trop cher (écart achat/vente et frais) |
| **D** | Moins précis que le marché, perte inférieure à 5 % |
| **E** | Moins précis que le marché, perte de 5 % ou plus |
| **?** | Moins de 10 matchs : pas assez de données |

Les nouveaux sports et les nouvelles compétitions (selon les saisons) apparaissent automatiquement.

---

## 8. Expérience outsiders

- **Question :** les outsiders (prix de 5 à 20 cts) gagnent-ils plus souvent que leur prix ne l'indique ? La calibration historique le laissait penser.
- **Méthode :** chaque soir, une photo de tous les marchés qui ferment dans la nuit. Un contrat virtuel par issue, acheté au prix de la première photo avant match.
- **Rapport :** taux de victoire par tranche de prix, intervalle de confiance à 95 % (Wilson), rendement, par nuit et toutes nuits cumulées. Les carnets vides sont exclus (pas d'acheteur, ou écart achat/vente > 10 cts).
- **Résultats après 2 nuits :** les outsiders gagnent **moins souvent** que leur prix (exemple : 5-10 cts, 4 % gagnés pour 7 % payé). Aucun biais en notre faveur pour l'instant.

---

## 9. Installation, scripts, clés API

### GitHub Actions (depuis le 20 novembre, PC éteint)
Tout tourne sur le dépôt privé `johannsaada/prediction-market`, fichier `.github/workflows/paris.yml` : le matin (7 h 30 UTC), le soir (16 h UTC) et les prises v8 (toutes les heures). Les lancements viennent de cron-job.org (3 tâches, jeton GitHub limité aux Actions de ce dépôt) : les horaires de GitHub partaient avec 6 à 8 heures de retard. La base vit dans la release `db` (`markets.db.gz`, la précédente dans `markets.prev.db.gz`), les rapports dans `reports.zip`. Les clés : le secret `ENV_FILE` contient tout le `.env` ; après un changement de `.env`, relancer `gh secret set ENV_FILE -R johannsaada/prediction-market < .env` (avec le compte perso). Pour voir les rapports sur le PC : `pull.cmd` (ajouter `db` pour la base). Les tâches Windows `PM-morning` / `PM-evening` sont à désactiver, sinon les quotas d'API sont consommés deux fois.

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python -m pytest -q
```

### Scripts sport (l'expérience)

| Commande | Rôle |
|---|---|
| `python -m scripts.daily morning\|evening\|late` | Les tâches quotidiennes (GitHub Actions, ou `daily.cmd`) ; `late` = prise v8 |
| `python -m scripts.collect_markets` | Marchés actifs avec du volume → `data/markets.db` (~2 min) |
| `python -m scripts.snapshot_tonight` | Photo des outsiders, pour les marchés qui ferment avant 6 h UTC |
| `python -m scripts.sports_predict [limite]` | Prévisions, paris v2 à v7 et ordres v5 pour les matchs avant la limite (par défaut : le lendemain à 6 h UTC) |
| `python -m scripts.sports_predict --late [limite]` | Prise v8 : tous les matchs qui commencent avant la limite (par défaut : dans 75 minutes) |
| `python -m scripts.fit_v6 [nuit]` | Recale les poids v6, les juge sur les nuits à partir de `nuit` (par défaut les 2 dernières), écrit `data/v6_weights.json` |
| `python -m scripts.maker_fill` | Ordres v5 : servis ou pas, d'après les vraies ventes. À lancer avant `sports_report` |
| `python -m scripts.sports_report` | Règle les paris et écrit le rapport sport (~10 min, il y a beaucoup de marchés) |
| `python -m scripts.outsider_report` | Rapport outsiders |
| `python -m scripts.ranking` | Classement et notes → `data/classement.html` |
| `python -m scripts.bilan_sports` | Gagné ou perdu par sport → `data/bilan.html` |
| `python -m scripts.clv` | CLV et ordres à notre prix → `data/reports/<date>-clv.txt` (historiques des prix mis en cache dans la table `clv_prices`) |
| `python -m scripts.report_html` | Page des paris → `data/pronostics.html` |
| `python -m scripts.export_predictions` | Excel → `data/pronostics.xlsx` |

### Anciens scripts (scanner, conservés)

| Commande | Rôle |
|---|---|
| `python -m scripts.scan_liquidity 50` | Peut-on entrer et sortir d'une position de 50 $, frais compris |
| `python -m scripts.scan_arbitrage 50` | Arbitrages neg-risk (pas utilisé : le projet n'est pas de l'arbitrage) |
| `python -m scripts.calibration 24 200` | Prix 24 h avant la fermeture comparé au résultat réel |
| `python -m scripts.paper_report` | Portefeuille d'arbitrage |

### Clés API (`.env`, jamais partagé, ignoré par git)

```
the_odds_api=...    # the-odds-api.com, gratuit : 500 crédits par mois (Pinnacle et autres bookmakers)
the_odds_api_2=...  # facultatif : deuxième clé, utilisée quand elle a plus de crédits que la première
api_football=...    # api-football.com, gratuit : 100 requêtes par jour (cotes Pinnacle foot, blessés)
api_football_2=...  # facultatif : d'autres clés api-football (noms commençant par api_football), utilisées l'une après l'autre
```

Consommation par soir :
- the-odds-api : 3 crédits par ligue US jouée (environ 15 par soir), plus 3 par ligue et par prise v8 (environ 40 à 80 par jour en tout). Le reste de crédits est écrit dans `data/daily.log`.
- api-football : 2 requêtes pour les matchs, 2 pour les blessés, 1 par match de foot pour les cotes. Plafond de 70 par lancement (le quota de 100 repart à minuit UTC). Une prise v8 fait 12 requêtes au plus et en garde 75 pour la prise du soir.
- Tester sans enregistrer de paris : `python -m scripts.sports_predict --dry` (consomme quand même environ 15 crédits et 4 requêtes).

Polymarket, ESPN et eloratings.net n'ont pas besoin de clé.
Ne pas créer plusieurs comptes pour contourner les quotas gratuits : les conditions d'utilisation l'interdisent. S'il en faut plus, prendre une offre payante.

---

## 10. Notes techniques (API)

- Gamma `/markets` : pages de 100, `offset > 2100` refusé. Utiliser `/markets/keyset` avec `after_cursor`.
- `volume_num_min` filtre côté serveur. Environ 80 % des marchés actifs n'ont jamais eu d'échange.
- Gamma cache les marchés fermés sans `closed=true`, même quand on les demande par `id`.
- CLOB `POST /books` : jusqu'à 500 tokens (1000 échoue). Les niveaux vont du pire au meilleur : le meilleur prix d'achat/vente est le dernier élément.
- Historique des prix : `/prices-history?market=<token>&interval=max&fidelity=60`.
- Vraies transactions : Data API `https://data-api.polymarket.com/v2/trades?condition=<conditionId>&limit=1000`, plus récentes d'abord, page suivante avec `cursor=<pagination.next_cursor>`. Côté preneur seulement par défaut. Les bornes `start`/`end` sont ignorées pour un marché. L'ancienne v1 répond 410.
- WebSocket public : `wss://ws-subscriptions-clob.polymarket.com/ws/market`, envoyer `{"assets_ids": [...], "type": "market"}`.
- Événements sportifs : `teams` (avec `ordering` domicile/extérieur), `startTime`, et `sportsMarketType` sur chaque marché.
- ESPN (sans clé) : scoreboard avec les cotes DraftKings (vainqueur, handicap, total, nul) et classements. Le basket universitaire demande `groups=50`.

---

## 11. Feuille de route

1. **Fin de semaine :** recaler les poids de la v3 sur environ 20 000 paris, par sport et type de pari, et recalibrer les probas. Fait le 18 novembre (v6, par type de pari : par sport, ça n'aidait pas).
2. **Données :** Pinnacle branché le 15 novembre (v4). Reste à faire : compositions (publiées trop tard pour la prise du soir), fatigue et calendrier.
3. **CLV :** fait le 15 novembre (rapport `clv`). Reste à l'ajouter au classement.
4. **Plusieurs prises par jour :** environ 1 h avant chaque vague de matchs, quand les cotes sont les plus justes.
5. **Ordres à notre prix** au lieu du prix affiché : simulation faite le 15 novembre (rapport `clv`), puis la v5 depuis le 18 novembre, avec la file d'attente et les vraies ventes. À confirmer sur plusieurs nuits.
6. **Parier de façon sélective :** seulement sur les segments notés A ou B, une fois prouvés.
7. **Plus tard :** modèle au niveau des joueurs (NBA), xG (foot). Vérifier la légalité de l'accès depuis Israël avant tout argent réel.
