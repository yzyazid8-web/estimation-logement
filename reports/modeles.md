# Comparaison des modèles

Réglage des hyperparamètres avec Optuna, meme budget pour chaque modèle (40 essais ou 20 minutes, au premier atteint) : entrainement sur un échantillon fixe de 200 000 ventes de juillet 2022 à mars 2023, mesure et arret anticipé sur 194 684 ventes d'avril à juin 2023. Le meilleur réglage est réentrainé sur tout l'apprentissage (865 967 ventes), puis mesuré une seule fois sur la validation (371 432 ventes du second semestre 2023). Le test reste verrouillé.

Deux cibles : le **prix** (son logarithme), ou l'**écart à la référence** (prix local récent × surface), le niveau des prix venant alors du prix local récent.

## Résultats sur la validation

| Modèle | Cible | MdAPE | PE10 | PE20 | Biais | Écart de MdAPE à la référence [IC 95 %] | Essais |
|---|---|---:|---:|---:|---:|---|---:|
| Référence métier | | 20,6 % | 26,4 % | 48,8 % | +2,2 % | | |
| XGBoost | écart à la référence | 15,5 % | 34,8 % | 60,0 % | +1,7 % | -5,1 pts [-5,2 pts ; -5,0 pts] | 13 |
| LightGBM | prix | 15,6 % | 34,5 % | 59,8 % | +1,5 % | -5,0 pts [-5,1 pts ; -4,9 pts] | 28 |
| LightGBM | écart à la référence | 15,6 % | 34,6 % | 59,8 % | +2,1 % | -5,0 pts [-5,1 pts ; -4,9 pts] | 30 |
| CatBoost | écart à la référence | 15,6 % | 34,6 % | 59,7 % | +2,1 % | -5,0 pts [-5,1 pts ; -4,9 pts] | 7 |
| CatBoost | prix | 15,6 % | 34,6 % | 59,7 % | +2,0 % | -5,0 pts [-5,1 pts ; -4,9 pts] | 8 |
| XGBoost | prix | 15,6 % | 34,5 % | 59,7 % | +1,6 % | -5,0 pts [-5,1 pts ; -4,9 pts] | 16 |
| Régression linéaire (Ridge) | écart à la référence | 17,1 % | 31,6 % | 56,1 % | +2,6 % | -3,5 pts [-3,6 pts ; -3,4 pts] | 40 |
| Régression linéaire (Ridge) | prix | 17,1 % | 31,6 % | 56,1 % | +2,6 % | -3,5 pts [-3,5 pts ; -3,4 pts] | 40 |

## Modèle retenu

**XGBoost, cible : écart à la référence** (MdAPE de 15,5 % sur la validation).

Règle fixée avant les résultats : le meilleur MdAPE ; si un modèle plus simple n'en est pas significativement éloigné (intervalle à 95 % qui contient 0), le plus simple.

- Régression linéaire (Ridge) (prix) contre le meilleur : +1,6 pts [+1,6 pts ; +1,7 pts]
- Régression linéaire (Ridge) (écart à la référence) contre le meilleur : +1,6 pts [+1,6 pts ; +1,7 pts]
- LightGBM (prix) contre le meilleur : +0,1 pts [+0,0 pts ; +0,1 pts]
- LightGBM (écart à la référence) contre le meilleur : +0,1 pts [+0,0 pts ; +0,1 pts]

## Controle de fuite : cible mélangée

LightGBM entrainé une fois sur les vrais prix, une fois sur les prix mélangés au hasard, et mesuré sur la période de réglage. Avec les prix mélangés, aucune variable ne doit permettre de retrouver le prix.

- vrais prix : MdAPE de 15,6 % ;
- prix mélangés : MdAPE de 42,9 %.
