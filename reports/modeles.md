# Comparaison des modèles

Réglage des hyperparamètres avec Optuna, meme budget pour chaque modèle (40 essais ou 20 minutes, au premier atteint) : entrainement sur un échantillon fixe de 200 000 ventes d'octobre 2021 à mars 2022, mesure et arret anticipé sur 247 310 ventes d'avril à juin 2022. Le meilleur réglage est réentrainé sur tout l'apprentissage (707 672 ventes), puis mesuré une seule fois sur la validation (484 399 ventes du second semestre 2022). Le test reste verrouillé.

Deux cibles : le **prix** (son logarithme), ou l'**écart à la référence** (prix local récent × surface), le niveau des prix venant alors du prix local récent.

## Résultats sur la validation

| Modèle | Cible | MdAPE | PE10 | PE20 | Biais | Écart de MdAPE à la référence [IC 95 %] | Essais |
|---|---|---:|---:|---:|---:|---|---:|
| Référence métier | | 20,6 % | 25,5 % | 48,7 % | -5,8 % | | |
| XGBoost | écart à la référence | 17,0 % | 30,9 % | 56,9 % | -4,1 % | -3,6 pts [-3,6 pts ; -3,5 pts] | 21 |
| LightGBM | écart à la référence | 17,1 % | 30,8 % | 56,7 % | -4,1 % | -3,5 pts [-3,6 pts ; -3,5 pts] | 30 |
| LightGBM | prix | 17,1 % | 30,7 % | 56,7 % | -4,2 % | -3,5 pts [-3,6 pts ; -3,4 pts] | 28 |
| XGBoost | prix | 17,2 % | 30,6 % | 56,5 % | -4,3 % | -3,4 pts [-3,5 pts ; -3,3 pts] | 15 |
| CatBoost | écart à la référence | 17,2 % | 30,5 % | 56,4 % | -4,1 % | -3,4 pts [-3,5 pts ; -3,3 pts] | 7 |
| CatBoost | prix | 17,2 % | 30,6 % | 56,4 % | -4,1 % | -3,4 pts [-3,4 pts ; -3,3 pts] | 6 |
| Régression linéaire (Ridge) | écart à la référence | 19,5 % | 27,1 % | 51,0 % | -3,7 % | -1,1 pts [-1,1 pts ; -1,0 pts] | 40 |
| Régression linéaire (Ridge) | prix | 19,5 % | 27,1 % | 51,0 % | -3,7 % | -1,1 pts [-1,1 pts ; -1,0 pts] | 40 |

## Modèle retenu

**XGBoost, cible : écart à la référence** (MdAPE de 17,0 % sur la validation).

Règle fixée avant les résultats : le meilleur MdAPE ; si un modèle plus simple n'en est pas significativement éloigné (intervalle à 95 % qui contient 0), le plus simple.

- Régression linéaire (Ridge) (prix) contre le meilleur : +2,5 pts [+2,4 pts ; +2,6 pts]
- Régression linéaire (Ridge) (écart à la référence) contre le meilleur : +2,5 pts [+2,4 pts ; +2,5 pts]
- LightGBM (prix) contre le meilleur : +0,1 pts [+0,0 pts ; +0,1 pts]
- LightGBM (écart à la référence) contre le meilleur : +0,1 pts [+0,0 pts ; +0,1 pts]

## Controle de fuite : cible mélangée

LightGBM entrainé une fois sur les vrais prix, une fois sur les prix mélangés au hasard, et mesuré sur la période de réglage. Avec les prix mélangés, aucune variable ne doit permettre de retrouver le prix.

- vrais prix : MdAPE de 17,8 % ;
- prix mélangés : MdAPE de 42,9 %.
