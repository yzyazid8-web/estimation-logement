# Fourchette de prix

Modèle retenu : LightGBM, cible : écart à la référence.

Prédiction conforme : à chaque mise à jour de DVF, un second modèle, avec les memes hyperparamètres, est entrainé sans les 3 derniers mois publiés. Ses erreurs sur ces mois, que le modèle n'a pas appris, donnent les bornes de la fourchette autour de l'estimation du modèle déployé. Chaque borne exclut au plus la moitié du risque, d'un coté comme de l'autre, pour que la fourchette suive une estimation trop haute ou trop basse.

Trois variantes : des bornes communes à toutes les ventes ; des bornes par groupe (appartement ou maison, Ile-de-France ou non) ; des bornes selon la difficulté de chaque vente. Pour la dernière, un modèle apprend l'erreur médiane attendue de chaque vente sur une moitié des ventes de calibration ; sur l'autre moitié, les erreurs divisées par cette difficulté donnent les bornes, qui sont ensuite multipliées par la difficulté de chaque vente estimée. La garantie de couverture reste la meme, mais la fourchette se resserre pour les ventes faciles et s'élargit pour les difficiles.

| Dernière vente connue | Ventes d'entrainement | Ventes de calibration | Calibration depuis |
|---|---:|---:|---|
| 2022-12-31 | 263 512 | 220 376 | 2022-10-01 |
| 2023-06-30 | 671 283 | 194 684 | 2023-04-01 |

## Couverture sur la validation

Couverture : part des vrais prix dans la fourchette. Largeur : largeur médiane de la fourchette, rapportée à l'estimation.

| Méthode | Niveau visé | Couverture | Largeur | Largeur, 1er et 3e quartiles | Sous la fourchette | Au-dessus |
|---|---:|---:|---:|---|---:|---:|
| Conforme, ensemble | 80 % | 79,8 % | 69,1 % | 66,7 % à 69,1 % | 10,8 % | 9,5 % |
| Conforme, ensemble | 90 % | 90,0 % | 99,2 % | 96,1 % à 99,2 % | 5,3 % | 4,7 % |
| Conforme, par groupe | 80 % | 79,8 % | 83,2 % | 55,3 % à 84,4 % | 10,9 % | 9,3 % |
| Conforme, par groupe | 90 % | 90,0 % | 115,1 % | 80,2 % à 116,9 % | 5,3 % | 4,7 % |
| Conforme, selon la difficulté | 80 % | 79,9 % | 63,3 % | 48,4 % à 84,3 % | 11,1 % | 9,0 % |
| Conforme, selon la difficulté | 90 % | 90,1 % | 85,5 % | 65,5 % à 113,8 % | 5,4 % | 4,5 % |

## Couverture par mois

| | Ventes | Conforme, ensemble, 80 % | Conforme, ensemble, 90 % | Conforme, par groupe, 80 % | Conforme, par groupe, 90 % | Conforme, selon la difficulté, 80 % | Conforme, selon la difficulté, 90 % |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2023-07 | 75 993 | 81,2 % | 90,7 % | 80,9 % | 90,6 % | 80,4 % | 90,4 % |
| 2023-08 | 54 198 | 81,3 % | 91,0 % | 81,8 % | 91,4 % | 81,3 % | 91,1 % |
| 2023-09 | 67 528 | 80,6 % | 90,7 % | 80,2 % | 90,5 % | 80,1 % | 90,4 % |
| 2023-10 | 60 552 | 79,7 % | 89,9 % | 79,5 % | 89,8 % | 79,7 % | 89,9 % |
| 2023-11 | 50 248 | 77,8 % | 88,7 % | 78,2 % | 88,9 % | 79,0 % | 89,4 % |
| 2023-12 | 62 913 | 77,4 % | 88,5 % | 78,0 % | 88,7 % | 78,6 % | 89,2 % |

## Couverture par groupe

| | Ventes | Conforme, ensemble, 80 % | Conforme, ensemble, 90 % | Conforme, par groupe, 80 % | Conforme, par groupe, 90 % | Conforme, selon la difficulté, 80 % | Conforme, selon la difficulté, 90 % |
|---|---:|---:|---:|---:|---:|---:|---:|
| appartement, Ile-de-France | 39 802 | 92,5 % | 96,8 % | 78,8 % | 89,4 % | 78,1 % | 88,6 % |
| appartement, hors Ile-de-France | 123 729 | 85,8 % | 94,3 % | 79,5 % | 89,8 % | 79,9 % | 90,1 % |
| maison, Ile-de-France | 17 430 | 86,5 % | 93,7 % | 80,3 % | 90,5 % | 79,6 % | 89,0 % |
| maison, hors Ile-de-France | 190 471 | 72,5 % | 85,4 % | 80,2 % | 90,2 % | 80,2 % | 90,5 % |

## Couverture par classe de difficulté prévue (1 : la plus facile)

| | Ventes | Conforme, ensemble, 80 % | Conforme, ensemble, 90 % | Conforme, par groupe, 80 % | Conforme, par groupe, 90 % | Conforme, selon la difficulté, 80 % | Conforme, selon la difficulté, 90 % |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 sur 5 | 74 287 | 94,1 % | 97,7 % | 88,1 % | 95,0 % | 77,6 % | 88,3 % |
| 2 sur 5 | 74 286 | 88,5 % | 95,5 % | 84,6 % | 92,9 % | 79,5 % | 89,3 % |
| 3 sur 5 | 74 286 | 82,3 % | 92,5 % | 81,4 % | 91,1 % | 79,6 % | 89,5 % |
| 4 sur 5 | 74 286 | 74,2 % | 87,9 % | 77,8 % | 89,1 % | 80,3 % | 90,5 % |
| 5 sur 5 | 74 287 | 59,7 % | 76,4 % | 67,2 % | 81,9 % | 82,3 % | 92,9 % |

## Largeur de la fourchette à 80 %

Largeur médiane rapportée à l'estimation.

| | Par groupe | Selon la difficulté |
|---|---:|---:|
| appartement, Ile-de-France | 40,7 % | 39,0 % |
| appartement, hors Ile-de-France | 57,0 % | 54,2 % |
| maison, Ile-de-France | 54,9 % | 52,3 % |
| maison, hors Ile-de-France | 84,4 % | 79,1 % |
| difficulté 1 sur 5 | 55,3 % | 38,4 % |
| difficulté 2 sur 5 | 57,0 % | 51,3 % |
| difficulté 3 sur 5 | 83,2 % | 63,3 % |
| difficulté 4 sur 5 | 84,4 % | 79,1 % |
| difficulté 5 sur 5 | 84,4 % | 108,3 % |
