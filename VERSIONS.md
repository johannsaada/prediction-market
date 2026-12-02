# Récapitulatif des versions du modèle sports

Arrêté le 20 novembre 2026 au matin, après la nuit du 19.

Mise : 10 $ par pari, sur tous les marchés de match. Le résultat est donné sur les paris réglés. Les matchs annulés et les carnets vides ne sont pas comptés. Les versions ne se remplacent pas : elles tournent toutes en même temps, et chacune reste figée une fois lancée.

## Les versions en un coup d'œil

| Version | Stratégie | Depuis | Comment on calcule la probabilité | Comment on achète | Paris par nuit | Nuits | Résultat cumulé | Pour 100 $ misés |
|---|---|---|---|---|---|---|---|---|
| **v2** | `sports_all` | 12 nov. | Cotes DraftKings (70 %) + nos stats (30 %) | Au prix affiché | tous (~2 000-3 500) | 8 | −17 092 $ | −6,4 $ |
| **v3** | `sports_v3` | 13 nov. | v2 mélangée avec le prix Polymarket (poids fixés sur la nuit du 12) | Au prix affiché | tous | 7 | −14 178 $ | −5,8 $ |
| **v4** | `sports_v4` | 15 nov. | Comme la v3, mais avec les cotes Pinnacle (plus précises) quand elles existent | Au prix affiché | tous | 5 | −7 671 $ | −5,3 $ |
| **v5** | `sports_v5` | 18 nov. | Mêmes paris que la v4 | Ordre posé au meilleur prix d'achat, sans frais ; compte seulement si de vrais vendeurs l'ont servi | ~100 servis sur ~2 400 | 2 | −106 $ | −3,9 $ |
| **v6** | `sports_v6` | 18 nov. | Comme la v4, mélange recalé par type de pari sur tous les résultats connus | Au prix affiché | tous | 2 | −3 844 $ | −6,7 $ |
| **v7** | `sports_v7` | 19 nov. | Même pari que la v6 | Au prix affiché, **seulement si l'écart vente/achat est de 2 cents ou moins** | ~500 (≈ 22 %) | 1 | −140 $ | −2,7 $ |
| **v8** | `sports_v8` | 20 nov. | Même pari que la v7 | Comme la v7, mais **pris dans les 75 minutes avant le match**, à toute heure (prise toutes les heures) | | 0 | | |
| **v9** | `sports_v9` | 22 nov. | v2, seulement sur les matchs où elle est d'accord avec Polymarket sur le vainqueur (2 cents près) | Au prix affiché, sur les autres marchés du match (handicap, total, score exact…) quand l'écart est de 2 cents ou moins et que le modèle voit 0 à 6 cents d'avance | ~250-500 | 0 | | |
| **v9.5** | `sports_v95` | 25 nov. | Comme la v9 | Comme la v9, mais l'avance est comptée **après les frais** Polymarket, et seulement si **les 10 $ sont en vente** au prix affiché | ~150 | 0 | | |
| **v9.6** | `sports_v96` | 26 nov. | Comme la v9 | Comme la v9 (avance comptée avant frais), mais **seulement si les 10 $ sont en vente** | | 0 | | |
| **v9.7** | `sports_v97` | 26 nov. | Comme la v9 | Comme la v9.6, **sans les paris à 10-30 c** | | 0 | | |
| **v9.8** | `sports_v98` | 26 nov. | Comme la v9 | Comme la v9, **sans les paris à 10-30 c** (pas de vérification des 10 $) | | 0 | | |
| **v9.9** | `sports_v99` | 2 déc. | Comme la v9 | Comme la v9, **seulement si les 10 $ sont en vente et à 50 c ou plus** | | 0 | | |
| **v8.1** | `sports_v81` | 2 déc. | Même pari que la v8 | Ordre posé **1 c sous le prix affiché**, dans les 75 min avant le match, sans frais ; compte seulement si de vrais vendeurs ont servi les 10 $ | | 0 | | |

Pour comparer les versions, il faut prendre les mêmes nuits, sinon on compare des nuits différentes :

| Mêmes nuits | v2 | v3 | v4 | v5 | v6 | v7 |
|---|---|---|---|---|---|---|
| Depuis le 15 (5 nuits) | −5,9 % | −5,3 % | −5,3 % | | | |
| Depuis le 18 (2 nuits) | −8,0 % | −6,6 % | −6,8 % | −3,9 % | −6,7 % | |
| Nuit du 19 seule | −3,9 % | −2,7 % | −2,7 % | −1,2 % | −3,2 % | −2,7 % |

**Depuis le 2 décembre, toutes les versions ne comptent que les paris où les 10 $ étaient en vente** au prix pris (sinon « pas 10 $ », hors résultats) : un vrai ordre de 10 $ n'aurait pas eu les autres à ce prix.

## Nuit par nuit (gain ou perte en $, et pour 100 $ misés)

| Nuit | v2 | v3 | v4 | v5 | v6 | v7 |
|---|---|---|---|---|---|---|
| 12 nov. | −1 141 (−5,1 %) | | | | | |
| 13 nov. | −1 860 (−6,2 %) | −1 694 (−5,7 %) | | | | |
| 14 nov. | −5 543 (−7,8 %) | −4 825 (−6,9 %) | | | | |
| 15 nov. | −1 300 (−4,4 %) | −1 170 (−4,0 %) | −1 183 (−4,1 %) | | | |
| 16 nov. | −2 001 (−7,6 %) | −2 005 (−7,7 %) | −1 934 (−7,4 %) | | | |
| 17 nov. | −608 (−2,0 %) | −651 (−2,2 %) | −609 (−2,0 %) | | | |
| 18 nov. | −3 781 (−10,4 %) | −3 246 (−9,0 %) | −3 352 (−9,3 %) | −94 (−5,3 %) | −3 165 (−8,8 %) | |
| 19 nov. | −859 (−3,9 %) | −587 (−2,7 %) | −593 (−2,7 %) | −12 (−1,2 %) | −679 (−3,2 %) | −140 (−2,7 %) |

Les chiffres d'une nuit peuvent encore bouger un peu, le temps que Polymarket règle les derniers marchés.

## Ce qu'on a appris, version par version

- **v2 → v3 :** mélanger notre modèle avec le prix Polymarket aide un peu, et c'est régulier : la v3 bat la v2 la plupart des nuits.
- **v3 → v4 :** les cotes Pinnacle changent très peu de choses. Elles sont presque identiques à celles de DraftKings (écart moyen de 0,4 %).
- **v5 :** on n'arrive pas à acheter moins cher en posant un ordre. Seulement 1 % des contrats sont servis, et pour 88 % des ordres, personne ne vend à ce prix avant le match.
- **v6 :** elle est un tout petit peu plus précise que la v4 sur le papier, mais elle prend presque les mêmes paris (99,3 % identiques). Le résultat est donc quasi identique.
- **v7 :** c'est la première version qui choisit ses paris. Le but est de perdre moins, pas de gagner. Il faut plusieurs nuits avant de conclure.

**Leçon principale :** notre modèle ne bat pas le prix Polymarket. On perd à peu près ce que coûte l'écart entre prix d'achat et prix de vente. Quand le modèle contredit le marché, c'est en général le marché qui a raison : ces paris-là perdaient −25 %.

## Pistes pour la suite

| Piste | Idée | Ce qu'il faut |
|---|---|---|
| Parier juste avant le match | Avoir une info aussi fraîche que celle du marché (absents, compositions) | Plusieurs prises par soir, PC allumé |
| Suivre Pinnacle | Parier quand Pinnacle bouge et que Polymarket n'a pas encore suivi | Prises fréquentes, plus de crédits API |
| Ordre entre achat et vente | Payer 55 au lieu de 60, en passant devant la file d'attente | Test sur les vrais échanges d'abord |
| Couper des sports | NBA, basket NCAA, football NCAA sont candidats | Décision vers le 27 novembre |
