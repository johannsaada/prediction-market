# Récapitulatif des versions du modèle sports

Mis à jour le 2 décembre 2026 au soir. Les résultats couvrent les nuits jusqu'au 1er décembre.

**Règles de calcul :**
- **Mise :** 10 $ par pari, sur les marchés de match.
- **Résultat :** il est donné sur les paris réglés, frais compris.
- **Paris non comptés :**
  - les matchs annulés (remboursés 50/50) ;
  - les carnets vides (personne ne vendait vraiment à ce prix) ;
  - depuis le 2 décembre, **pour toutes les versions**, les paris où les 10 $ n'étaient pas en vente au prix pris (« pas 10 $ »). Un vrai ordre de 10 $ ne les aurait pas obtenus à ce prix.
- **Versions :** elles ne se remplacent pas. Elles tournent toutes en même temps, et chacune reste figée une fois lancée. Une amélioration devient une nouvelle version.

## Les versions en cours

| Version | Stratégie | Depuis | Quels paris | Comment on achète | Paris par nuit | Paris comptés | Gagnés | Prix moyen payé | Résultat | Pour 100 $ misés |
|---|---|---|---|---|---|---|---|---|---|---|
| **v4** | `sports_v4` | 15 nov. | Tous les marchés de match : cotes Pinnacle ou DraftKings, nos stats et le prix Polymarket mélangés | Au prix affiché | ~4 500 | 42 845 | 76,1 % | 79,9 c | −20 285 $ | −4,7 $ |
| **v7** | `sports_v7` | 19 nov. | Le pari de la v6 (v4 recalée par type de pari) | Au prix affiché, **seulement si l'écart vente/achat est de 2 c ou moins** | ~1 400 | 14 928 | 74,2 % | 75,1 c | −2 230 $ | −1,5 $ |
| **v7.1** | `sports_v71` | 3 déc. | Le pari de la v7, **sans le basket, ni le score exact et le résultat à la mi-temps du foot** | Comme la v7 | | | | | | |
| **v7.2** | `sports_v72` | 17 déc. | Le pari de la v7 | **Ordre posé 1 c sous le prix affiché** à 18 h, comme la v8.1, gardé jusqu'au match. Il compte seulement si de vrais vendeurs ont servi les 10 $ | | | | | | |
| **v8** | `sports_v8` | 21 nov. | Le pari de la v7 | Comme la v7, mais **pris dans les 75 min avant le match** (prise toutes les heures) | ~1 900 | 20 991 | 76,5 % | 77,3 c | −2 705 $ | −1,3 $ |
| **v8.1** | `sports_v81` | 2 déc. | Le pari de la v8 | **Ordre posé 1 c sous le prix affiché**, sans frais, gardé jusqu'au match. Il compte seulement si de vrais vendeurs ont servi les 10 $ | | | | | | |
| **v8.2** | `sports_v82` | 3 déc. | Le pari de la v8, **sans le basket, ni le score exact et le résultat à la mi-temps du foot** | Comme la v8 | | | | | | |
| **v8.3** | `sports_v83` | 17 déc. | Le pari de la v8 | **Ordre posé 2 c sous le prix affiché** (la v8.1 : 1 c), sans frais, gardé jusqu'au match, derrière les ordres déjà posés à ce prix. Il compte seulement si de vrais vendeurs ont servi les 10 $ | | | | | | |
| **v8.4** | `sports_v84` | 23 déc. | Le pari de la v8 | **Ordre posé 3 c sous le prix affiché**, comme la v8.3 (2 c) et la v8.1 (1 c). Il compte seulement si de vrais vendeurs ont servi les 10 $ | | | | | | |
| **v8.3.1** | `sports_v831` | 27 déc. | Le pari de la v8, **seulement sur 19 ligues de foot qu'aucune autre version ne prend** (Arabie saoudite, Portugal, Suisse, Inde, Belgique, Grèce, Norvège, Roumanie, Tchéquie, Turquie D2, Pays-Bas D2, Angleterre D4 et D5, Costa Rica, coupes d'Espagne, de France, d'Italie, du Portugal et de la Ligue anglaise), **plus l'Euroligue et le basket australien (NBL)**, avec les cotes Pinnacle seules | Comme la v8.3 : **ordre posé 2 c sous le prix affiché**. Il compte seulement si de vrais vendeurs ont servi les 10 $ | | | | | | |
| **v8.3.2** | `sports_v832` | 27 déc. | **Tennis (ATP, WTA, ITF) et e-sport (CS2, Dota 2, Valorant, LoL), sans modèle : le favori de Polymarket** (le côté au-dessus de 50 c), carnet de 2 c au plus, dans les 75 min avant le match. La v8 prend le favori Polymarket dans 99,97 % des cas | Comme la v8.3 : **ordre posé 2 c sous le prix affiché**. Il compte seulement si de vrais vendeurs ont servi les 10 $ | | | | | | |
| **v11** | `sports_v11` | 28 déc. | **Tout l'e-sport** (CS2, Dota 2, Valorant, LoL, Mobile Legends, Call of Duty, Rainbow Six, Overwatch ; match, cartes et totaux) : **le favori de Polymarket**, dans les 75 min avant le match, quel que soit le carnet | **Au prix affiché**, si les 10 $ sont en vente | | | | | | |
| **v11.1** | `sports_v111` | 28 déc. | Le pari de la v11 | **Ordre posé 1 c sous le prix affiché**, comme la v8.1. Il compte seulement si de vrais vendeurs ont servi les 10 $ | | | | | | |
| **v8.3K** | `sports_v83k` | 28 déc. | Le pari de la v8.3, **seulement sur le vainqueur du match**, quand Kalshi a le même match (NBA, NFL, NHL, NCAA, grands championnats de foot) | **Sur Kalshi** : ordre posé 2 c sous le prix Kalshi, avec ses frais de « maker » (toujours comptés). Rempli d'après les vraies transactions Kalshi ; il compte seulement si les 10 $ sont servis | | | | | | |
| **v9** | `sports_v9` | 22 nov. | Matchs où notre modèle v2 et Polymarket sont d'accord sur le vainqueur (à 2 c près) : les autres marchés du match (handicap, total, score exact…) où le modèle voit 0 à 6 c d'avance | Au prix affiché, si l'écart vente/achat est de 2 c ou moins | ~500 | 4 018 | 44,9 % | 46,4 c | −2 145 $ | −5,3 $ |
| **v9.6** | `sports_v96` | 26 nov. | Comme la v9 | Comme la v9, seulement si les 10 $ sont en vente | ~450 | 2 990 | 44,6 % | 47,1 c | −2 924 $ | −9,8 $ |
| **v9.7** | `sports_v97` | 26 nov. | Comme la v9, **sans les paris à 10-30 c** | Comme la v9.6 | ~400 | 2 537 | 49,7 % | 52,0 c | −2 082 $ | −8,2 $ |
| **v9.9** | `sports_v99` | 2 déc. | Comme la v9, **seulement à 50 c ou plus** | Comme la v9.6 | ~200 | | | | | |
| **v9.9.1** | `sports_v991` | 17 déc. | Le pari de la v9.9 | **Ordre posé 1 c sous le prix affiché** à 18 h, comme la v8.1, gardé jusqu'au match. Il compte seulement si de vrais vendeurs ont servi les 10 $ | | | | | | |
| **v10** | aucune (calculée) | 11 déc. | **Aucun pari à elle** : les paris des autres versions qui tombent dans une des 45 pépites choisies le 11 déc. (liste dans `app/analysis/bets.py`, `V10_RULES`). Un même pari pris par plusieurs versions compte une fois ; la colonne `pepite` dit quelle pépite l'a choisi. Jugée seulement sur les nuits à partir du 11 déc. | Comme la version d'où vient le pari | | | | | | |
| **v10.1** | aucune (calculée) | 11 déc. | La v10, **seulement avec les 26 pépites de plus de 100 paris** (du 18 nov. au 10 déc.) | Comme la version d'où vient le pari | | | | | | |
| **v10.2** | aucune (calculée) | 11 déc. (ajoutée le 13) | La v10, **seulement avec les 7 pépites de plus de 500 paris** : v8 NFL (moins d'1 h, handicap, 70 c et plus), v7 handicap 70 c et plus, v7 NFL handicap, v9.9 70 c et plus, v8.1 basket | Comme la version d'où vient le pari | | | | | | |
| **v10.3** | aucune (calculée) | 14 déc. | La v10, **sans les 12 pépites de la famille v9** (v9, v9.6, v9.7, v9.9) : il en reste 33. Du 11 au 13 déc., ces 12 pépites faisaient −385 $ des −746 $ de la v10 | Comme la version d'où vient le pari | | | | | | |

**Comment lire « Gagnés » et « Prix moyen payé » :** un pari payé 77 c doit gagner plus de 77 fois sur 100 pour rapporter. La v8 gagne 76,5 % de ses paris, mais paie en moyenne 77,3 c : elle perd donc un peu.

**v9 et v9.6 sont devenues identiques.** Depuis que la v9 ne compte que les paris où les 10 $ sont en vente, elle prend exactement les mêmes paris que la v9.6, à partir du 27 nov. Elles ne diffèrent que sur la nuit du 26.

## Mêmes nuits (26 nov. – 1er déc., 6 nuits)

On ne peut comparer les versions que sur les mêmes nuits. Sinon, on compare des matchs différents.

| | v4 | v7 | v8 | v9 | v9.6 | v9.7 |
|---|---|---|---|---|---|---|
| Paris comptés | 21 721 | 8 295 | 11 741 | 3 008 | 2 990 | 2 537 |
| Résultat | −9 923 $ | −1 261 $ | −1 396 $ | −2 558 $ | −2 924 $ | −2 082 $ |
| Pour 100 $ misés | −4,6 $ | −1,5 $ | −1,2 $ | −8,5 $ | −9,8 $ | −8,2 $ |

## Nuit par nuit (gain ou perte en $, et pour 100 $ misés)

| Nuit | v4 | v7 | v8 | v9 | v9.6 | v9.7 |
|---|---|---|---|---|---|---|
| 20 nov. | −981 (−4,2 %) | −142 (−2,6 %) | | | | |
| 21 nov. | −1 538 (−3,4 %) | +121 (+0,6 %) | −132 (−0,7 %) | | | |
| 22 nov. | −618 (−1,9 %) | −179 (−1,5 %) | −223 (−1,0 %) | −491 (−17,8 %) | | |
| 23 nov. | −1 372 (−5,0 %) | −82 (−1,0 %) | −264 (−2,2 %) | +1 024 (+38,2 %) | | |
| 24 nov. | −2 735 (−7,7 %) | −464 (−2,9 %) | −382 (−2,1 %) | −120 (−2,6 %) | | |
| 25 nov.* | | | −308 (−1,5 %) | | | |
| 26 nov. | −996 (−4,4 %) | −258 (−2,9 %) | −17 (−0,2 %) | −483 (−20,5 %) | −849 (−38,9 %) | −572 (−30,9 %) |
| 27 nov. | −1 748 (−4,8 %) | −840 (−5,2 %) | −358 (−1,7 %) | −700 (−11,5 %) | −700 (−11,5 %) | −424 (−8,3 %) |
| 28 nov. | −3 343 (−5,1 %) | +78 (+0,3 %) | −570 (−1,5 %) | −1 191 (−11,9 %) | −1 191 (−11,9 %) | −849 (−10,1 %) |
| 29 nov. | −1 778 (−3,4 %) | −41 (−0,2 %) | +119 (+0,4 %) | −352 (−6,1 %) | −352 (−6,1 %) | −100 (−2,0 %) |
| 30 nov. | −620 (−4,1 %) | −152 (−2,4 %) | −119 (−1,9 %) | −73 (−2,9 %) | −73 (−2,9 %) | −221 (−10,2 %) |
| 1er déc. | −1 439 (−5,7 %) | −48 (−0,5 %) | −451 (−3,9 %) | +240 (+7,4 %) | +240 (+7,4 %) | +85 (+2,9 %) |

\* Les paris du soir du 25 nov. ont été perdus : l'envoi de la base sur GitHub a échoué. Seuls ceux de la v8, pris pendant la nuit, sont restés. Depuis, l'envoi réessaie et garde une copie de secours.

Les chiffres d'une nuit peuvent encore bouger un peu, le temps que Polymarket règle les derniers marchés.

## Les versions arrêtées

Elles ont été arrêtées le 29 nov., au choix de l'utilisateur. Leurs probabilités sont toujours calculées, parce que v4, v7 et v8 sont construites dessus. Elles ne prennent plus de paris.

| Version | Stratégie | Période | Idée | Résultat | Pourquoi arrêtée |
|---|---|---|---|---|---|
| **v2** | `sports_all` | 12-28 nov. | Cotes DraftKings (70 %) + nos stats (30 %), tous les marchés | −6,4 % jusqu'au 19 nov. | Moins bonne que la v4 |
| **v3** | `sports_v3` | 13-28 nov. | v2 mélangée avec le prix Polymarket | −5,8 % jusqu'au 19 nov. | La v4 fait pareil, avec Pinnacle |
| **v5** | `sports_v5` | 18-28 nov. | Paris de la v4, ordre posé au meilleur prix d'achat à 18 h | 1 % des contrats servis | Personne ne vend à ce prix à 18 h |
| **v6** | `sports_v6` | 18-28 nov. | v4 recalée par type de pari | −6,7 % jusqu'au 19 nov. | 99,3 % des mêmes paris que la v4 ; la v7 la filtre |
| **v9.5** | `sports_v95` | 25-28 nov. | v9, avance comptée après frais, 10 $ en vente | | Trop proche de la v9.6 |
| **v9.8** | `sports_v98` | 26-28 nov. | v9 sans les paris à 10-30 c, sans vérifier les 10 $ | | Pas d'intérêt pour l'utilisateur |

## Ce qu'on a appris

- **Notre modèle ne bat pas le prix Polymarket.** Le taux de gain est presque toujours égal au prix payé. On perd à peu près l'écart d'achat et les frais. Quand le modèle contredit le marché, c'est en général le marché qui a raison : ces paris-là perdaient −25 %.
- **Choisir des carnets serrés aide (v7, v8).** On passe de −4,7 % (v4) à environ −1,3 %. La v8 est la plus régulière : 10 nuits sur 11 entre −2,2 % et +0,4 %. Il lui manque environ 1 c par pari pour passer au-dessus de zéro. C'est l'idée de la v8.1.
- **Les paris pas chers perdent beaucoup** (toutes versions sauf v4, jusqu'au 30 nov.) :

  | Prix | Résultat |
  |---|---|
  | 0-10 c | −22 % |
  | 10-30 c | −27 % |
  | 30-50 c | −10 % |
  | 50-70 c | −2 % |
  | 70 c et plus | −0,5 % |

  Exemple : un pari à 5 c gagne 4 fois sur 100, pas 5. C'est un biais connu des marchés de paris (les outsiders sont trop chers).
- **Toute la perte de la v9 vient des paris sous 50 c.** À 50 c et plus, elle était à zéro (1 675 paris, −4 $). Sous 50 c, elle perdait −3 654 $ sur 2 743 paris. C'est l'idée de la v9.9.
- **La v9 a des nuits très irrégulières :** +38 % le 23 nov., −20 % le 26. Sa seule grosse nuit gagnante est venue d'environ 28 paris sur le championnat saoudien.
- **Le basket perd partout** (analyse du 3 déc. : familles cherchées sur les nuits du 18 au 27 nov., vérifiées sur celles du 28 nov. au 2 déc., chaque pari compté une fois, fiabilité par match). Basket NCAA −7 %, NBA −6 %, sur toutes les nuits et dans toutes les versions. Aucune famille ne gagne de façon fiable. Sans le basket, le score exact et la mi-temps du foot, la v8 fait −0,01 % puis +0,25 %, la v7 −0,58 % puis +1,17 %. C'est l'idée de la v7.1 et de la v8.2.
- **Acheter moins cher avec un ordre posé ne marche pas à 18 h (v5)** : 1 % des contrats servis. La v8.1 refait l'essai juste avant le match, quand il y a plus d'échanges.

## Pistes pour la suite

| Piste | Idée | État |
|---|---|---|
| **v8.1** | Payer 1 c de moins que la v8 avec un ordre posé | Lancée le 2 déc. |
| **v9.9** | v9 sans les paris sous 50 c | Lancée le 2 déc. |
| **v10** | Les 45 meilleures pépites des autres versions, réunies | Lancée le 11 déc. |
| **v10.1** | La v10, seulement les pépites de plus de 100 paris | Lancée le 11 déc. |
| **v10.2** | La v10, seulement les pépites de plus de 500 paris | Ajoutée le 13 déc., comptée depuis le 11 |
| **v10.3** | La v10, sans les pépites de la famille v9 | Lancée le 14 déc. |
| **v8.3** | v8.1 avec l'ordre 2 c sous le prix au lieu d'1 c | Lancée le 17 déc. |
| **v8.4** | v8.1 avec l'ordre 3 c sous le prix | Lancée le 23 déc. |
| **v8.3.1** | v8.3 sur 19 ligues de foot, l'Euroligue et la NBL, que personne ne prenait | Lancée le 27 déc. |
| **v8.3.2** | L'ordre de la v8.3 sur le favori Polymarket, en tennis et en e-sport (sans modèle) | Lancée le 27 déc. |
| **v11 / v11.1** | Le favori Polymarket sur tout l'e-sport, au prix affiché / avec l'ordre 1 c sous le prix | Lancées le 28 déc. |
| **v8.3K** | La v8.3 achetée sur Kalshi au lieu de Polymarket (vainqueur du match) | Lancée le 28 déc. |
| **v7.2 / v9.9.1** | v7 / v9.9 avec l'ordre de la v8.1 (1 c sous le prix) | Lancées le 17 déc. |
| **v7.1 / v8.2** | v7 / v8 sans le basket, le score exact et la mi-temps du foot | Lancées le 3 déc. |
| Contrôle des carnets | 3 s après chaque pari, relire le carnet et calculer le vrai prix des 10 $ (table `fill_checks`) | Mesure depuis le 3 déc. |
| **v13** | Nouvelles de dernière minute : compositions du foot environ 1 h avant, blessés NBA et NFL (ESPN). On parie quand la nouvelle est sortie mais que le prix n'a pas encore bougé | À construire |
| Résumé Telegram | Le résumé de la nuit sur le téléphone, chaque matin | En attente du token du bot |
| Couper des sports | Basket : fait dans v7.1 / v8.2. Football US NCAA (−5,6 %) | À voir |
