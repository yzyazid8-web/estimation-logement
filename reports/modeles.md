# Comparaison des modèles

Réglage des hyperparamètres avec Optuna, meme budget pour chaque modèle (40 essais ou 20 minutes, au premier atteint) : entrainement sur un échantillon fixe de 200 000 ventes de juillet 2022 à mars 2023, mesure et arret anticipé sur 194 684 ventes d'avril à juin 2023. Le meilleur réglage est réentrainé sur tout l'apprentissage (865 967 ventes), puis mesuré une seule fois sur la validation (371 432 ventes du second semestre 2023). Le test reste verrouillé.

Deux cibles : le **prix** (son logarithme), ou l'**écart à la référence** (prix local récent × surface), le niveau des prix venant alors du prix local récent.

## Résultats sur la validation

| Modèle | Cible | MdAPE | PE10 | PE20 | Biais | Écart de MdAPE à la référence [IC 95 %] | Essais |
|---|---|---:|---:|---:|---:|---|---:|
| Référence métier | | 20,6 % | 26,4 % | 48,8 % | +2,2 % | | |
| XGBoost | écart à la référence | 17,4 % | 30,9 % | 55,6 % | +1,5 % | -3,2 pts [-3,3 pts ; -3,1 pts] | 22 |
| XGBoost | prix | 17,5 % | 30,7 % | 55,4 % | +1,0 % | -3,1 pts [-3,1 pts ; -3,0 pts] | 32 |
| LightGBM | écart à la référence | 17,5 % | 30,8 % | 55,4 % | +1,7 % | -3,1 pts [-3,1 pts ; -3,0 pts] | 33 |
| LightGBM | prix | 17,6 % | 30,7 % | 55,2 % | +1,1 % | -3,0 pts [-3,1 pts ; -2,9 pts] | 33 |
| CatBoost | écart à la référence | 17,7 % | 30,5 % | 54,9 % | +2,1 % | -2,9 pts [-3,0 pts ; -2,8 pts] | 8 |
| CatBoost | prix | 17,7 % | 30,5 % | 54,9 % | +2,0 % | -2,9 pts [-3,0 pts ; -2,8 pts] | 7 |
| Régression linéaire (Ridge) | écart à la référence | 19,9 % | 27,3 % | 50,1 % | +2,6 % | -0,7 pts [-0,7 pts ; -0,6 pts] | 40 |
| Régression linéaire (Ridge) | prix | 19,9 % | 27,3 % | 50,1 % | +2,6 % | -0,6 pts [-0,7 pts ; -0,6 pts] | 40 |

## Modèle retenu

**XGBoost, cible : écart à la référence** (MdAPE de 17,4 % sur la validation).

Règle fixée avant les résultats : le meilleur MdAPE ; si un modèle plus simple n'en est pas significativement éloigné (intervalle à 95 % qui contient 0), le plus simple.

- Régression linéaire (Ridge) (prix) contre le meilleur : +2,5 pts [+2,5 pts ; +2,6 pts]
- Régression linéaire (Ridge) (écart à la référence) contre le meilleur : +2,5 pts [+2,5 pts ; +2,6 pts]
- LightGBM (prix) contre le meilleur : +0,2 pts [+0,1 pts ; +0,2 pts]
- LightGBM (écart à la référence) contre le meilleur : +0,1 pts [+0,1 pts ; +0,2 pts]

## Controle de fuite : cible mélangée

LightGBM entrainé une fois sur les vrais prix, une fois sur les prix mélangés au hasard, et mesuré sur la période de réglage. Avec les prix mélangés, aucune variable ne doit permettre de retrouver le prix.

- vrais prix : MdAPE de 17,9 % ;
- prix mélangés : MdAPE de 43,2 %.
