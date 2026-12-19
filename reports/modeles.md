# Comparaison des modèles

Réglage des hyperparamètres avec Optuna, meme budget pour chaque modèle (40 essais ou 20 minutes, au premier atteint) : entrainement sur un échantillon fixe de 200 000 ventes de juillet à septembre 2022, mesure et arret anticipé sur 220 376 ventes d'octobre à décembre 2022.

Le modèle ne voit que les ventes déjà publiées. DVF est mis à jour en avril (ventes jusqu'à fin décembre) et en octobre (ventes jusqu'à fin juin), et une mise à jour compte à partir du mois suivant. Le meilleur réglage est donc réentrainé à chaque mise à jour, puis mesuré sur la validation (371 432 ventes du second semestre 2023). Le test reste verrouillé.

| Ventes estimées | Dernière vente connue | Ventes apprises |
|---:|---|---:|
| 258 271 | 2022-12-31 | 483 888 |
| 113 161 | 2023-06-30 | 865 967 |

Deux cibles : le **prix** (son logarithme), ou l'**écart à la référence** (prix local récent × surface), le niveau des prix venant alors du prix local récent.

## Résultats sur la validation

| Modèle | Cible | MdAPE | PE10 | PE20 | Biais | Écart de MdAPE à la référence [IC 95 %] | Essais |
|---|---|---:|---:|---:|---:|---|---:|
| Référence métier | | 20,6 % | 26,2 % | 48,8 % | +1,8 % | | |
| LightGBM | prix | 15,7 % | 34,4 % | 59,4 % | +2,6 % | -4,9 pts [-5,0 pts ; -4,8 pts] | 26 |
| XGBoost | écart à la référence | 15,7 % | 34,3 % | 59,1 % | +3,6 % | -4,9 pts [-5,0 pts ; -4,8 pts] | 12 |
| CatBoost | écart à la référence | 15,8 % | 34,3 % | 59,1 % | +3,8 % | -4,9 pts [-4,9 pts ; -4,8 pts] | 6 |
| LightGBM | écart à la référence | 15,8 % | 34,3 % | 59,1 % | +3,8 % | -4,8 pts [-4,9 pts ; -4,8 pts] | 28 |
| XGBoost | prix | 15,8 % | 34,2 % | 59,1 % | +3,2 % | -4,8 pts [-4,9 pts ; -4,7 pts] | 13 |
| CatBoost | prix | 15,8 % | 34,1 % | 59,0 % | +3,8 % | -4,8 pts [-4,9 pts ; -4,7 pts] | 7 |
| Régression linéaire (Ridge) | écart à la référence | 17,3 % | 31,5 % | 55,8 % | +4,2 % | -3,3 pts [-3,4 pts ; -3,3 pts] | 40 |
| Régression linéaire (Ridge) | prix | 17,3 % | 31,5 % | 55,7 % | +4,1 % | -3,3 pts [-3,4 pts ; -3,3 pts] | 40 |

## Modèle retenu

**LightGBM, cible : prix** (MdAPE de 15,7 % sur la validation).

Règle fixée avant les résultats : le meilleur MdAPE ; si un modèle plus simple n'en est pas significativement éloigné (intervalle à 95 % qui contient 0), le plus simple.

- Régression linéaire (Ridge) (prix) contre le meilleur : +1,6 pts [+1,5 pts ; +1,6 pts]
- Régression linéaire (Ridge) (écart à la référence) contre le meilleur : +1,6 pts [+1,5 pts ; +1,6 pts]

## Erreur et biais par mois

Modèle retenu et référence métier, mois par mois sur la validation.

| Mois | Ventes | MdAPE | Biais | MdAPE de la référence | Biais de la référence |
|---|---:|---:|---:|---:|---:|
| 2023-07 | 75 993 | 14,8 % | +1,0 % | 19,8 % | -0,4 % |
| 2023-08 | 54 198 | 15,0 % | +1,2 % | 20,0 % | -0,3 % |
| 2023-09 | 67 528 | 15,5 % | +2,5 % | 20,3 % | +0,8 % |
| 2023-10 | 60 552 | 16,3 % | +3,5 % | 20,9 % | +1,7 % |
| 2023-11 | 50 248 | 16,4 % | +3,8 % | 21,5 % | +4,6 % |
| 2023-12 | 62 913 | 16,7 % | +4,4 % | 21,7 % | +5,4 % |

## Controle de fuite : cible mélangée

LightGBM entrainé une fois sur les vrais prix, une fois sur les prix mélangés au hasard, et mesuré sur la période de réglage. Avec les prix mélangés, aucune variable ne doit permettre de retrouver le prix.

- vrais prix : MdAPE de 15,7 % ;
- prix mélangés : MdAPE de 43,7 %.
