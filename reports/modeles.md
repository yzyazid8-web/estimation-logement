# Comparaison des modèles

Réglage des hyperparamètres avec Optuna, meme budget pour chaque modèle (40 essais ou 20 minutes, au premier atteint) : entrainement sur un échantillon fixe de 200 000 ventes de juillet 2022 à mars 2023, mesure et arret anticipé sur 194 684 ventes d'avril à juin 2023. Le meilleur réglage est réentrainé sur tout l'apprentissage (865 967 ventes), puis mesuré une seule fois sur la validation (371 432 ventes du second semestre 2023). Le test reste verrouillé.

Deux cibles : le **prix** (son logarithme), ou l'**écart à la référence** (prix local récent × surface), le niveau des prix venant alors du prix local récent.

## Résultats sur la validation

| Modèle | Cible | MdAPE | PE10 | PE20 | Biais | Écart de MdAPE à la référence [IC 95 %] | Essais |
|---|---|---:|---:|---:|---:|---|---:|
| Référence métier | | 20,6 % | 26,4 % | 48,8 % | +2,2 % | | |
| XGBoost | écart à la référence | 17,1 % | 31,3 % | 56,2 % | +1,0 % | -3,4 pts [-3,5 pts ; -3,4 pts] | 13 |
| LightGBM | écart à la référence | 17,3 % | 31,1 % | 55,9 % | +1,4 % | -3,3 pts [-3,4 pts ; -3,2 pts] | 29 |
| LightGBM | prix | 17,3 % | 31,2 % | 56,0 % | +0,6 % | -3,3 pts [-3,4 pts ; -3,2 pts] | 28 |
| CatBoost | écart à la référence | 17,3 % | 31,0 % | 55,7 % | +1,4 % | -3,3 pts [-3,3 pts ; -3,2 pts] | 7 |
| CatBoost | prix | 17,3 % | 31,0 % | 55,8 % | +1,3 % | -3,2 pts [-3,3 pts ; -3,2 pts] | 6 |
| XGBoost | prix | 17,4 % | 31,0 % | 55,7 % | +0,8 % | -3,2 pts [-3,3 pts ; -3,1 pts] | 17 |
| Régression linéaire (Ridge) | écart à la référence | 20,0 % | 27,0 % | 50,1 % | +2,1 % | -0,6 pts [-0,7 pts ; -0,6 pts] | 40 |
| Régression linéaire (Ridge) | prix | 20,0 % | 27,0 % | 50,0 % | +2,0 % | -0,6 pts [-0,7 pts ; -0,5 pts] | 40 |

## Modèle retenu

**XGBoost, cible : écart à la référence** (MdAPE de 17,1 % sur la validation).

Règle fixée avant les résultats : le meilleur MdAPE ; si un modèle plus simple n'en est pas significativement éloigné (intervalle à 95 % qui contient 0), le plus simple.

- Régression linéaire (Ridge) (prix) contre le meilleur : +2,8 pts [+2,8 pts ; +2,9 pts]
- Régression linéaire (Ridge) (écart à la référence) contre le meilleur : +2,8 pts [+2,7 pts ; +2,9 pts]
- LightGBM (prix) contre le meilleur : +0,1 pts [+0,1 pts ; +0,2 pts]
- LightGBM (écart à la référence) contre le meilleur : +0,1 pts [+0,1 pts ; +0,1 pts]

## Controle de fuite : cible mélangée

LightGBM entrainé une fois sur les vrais prix, une fois sur les prix mélangés au hasard, et mesuré sur la période de réglage. Avec les prix mélangés, aucune variable ne doit permettre de retrouver le prix.

- vrais prix : MdAPE de 17,7 % ;
- prix mélangés : MdAPE de 43,0 %.
