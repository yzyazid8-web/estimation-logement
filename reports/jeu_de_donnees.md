# Jeu de données et référence

## Ventes par période

Apprentissage : juillet 2022 à juin 2023, dont avril à juin 2023 pour le réglage des hyperparamètres. Validation : second semestre 2023, pour choisir le modèle. Test verrouillé : 2024 et 2025. Janvier 2021 à juin 2022 servent seulement d'historique : les 18 mois dont a besoin la première vente de l'apprentissage.

| Étape | historique | apprentissage | validation | test |
|---|---:|---:|---:|---:|
| ventes nettoyées | 1 505 241 | 896 467 | 385 536 | 1 520 604 |
| maisons de 1 ha de terrain au plus | 1 479 277 | 881 673 | 378 982 | 1 495 609 |
| prix au m2 à moins de 5 fois la médiane | 1 451 435 | 865 967 | 371 432 | 1 468 391 |
| sans l'historique (janvier 2021 à juin 2022) | 0 | 865 967 | 371 432 | 1 468 391 |

## Prix local récent

Prix médian au m2 des ventes de la meme commune et du meme type de bien, conclues de 18 à 6 mois avant la vente : DVF est publié avec plusieurs mois de retard, une estimation ne connait donc pas les ventes les plus récentes. Médiane du département quand la commune en compte moins de 10.

Tendance du département : évolution du prix médian au m2 (meme département, meme type) entre les ventes de 18 à 12 mois avant la vente et celles de 12 à 6 mois avant. Elle indique au modèle si le marché montait ou baissait, avec les seules ventes déjà publiées.

| Période | Ventes | Commune | Département | Aucun |
|---|---:|---:|---:|---:|
| apprentissage | 865 967 | 90,1 % | 9,9 % | 0,0 % |
| validation | 371 432 | 88,6 % | 11,4 % | 0,0 % |
| test | 1 468 391 | 86,6 % | 13,4 % | 0,0 % |

## Référence métier sur la validation

Prix estimé = prix local récent au m2 × surface. MdAPE : erreur médiane en % ; PE10 et PE20 : part des estimations à moins de 10 % et 20 % du prix ; biais : erreur relative médiane (positive quand on surestime).

| Groupe | Ventes | MdAPE | PE10 | PE20 | Biais |
|---|---:|---:|---:|---:|---:|
| ensemble | 371 432 | 20,6 % | 26,4 % | 48,9 % | 2,2 % |
| appartement | 163 531 | 18,7 % | 28,8 % | 52,8 % | 1,4 % |
| appartement, Ile-de-France | 39 802 | 15,3 % | 34,9 % | 61,1 % | 5,2 % |
| appartement, hors Ile-de-France | 123 729 | 20,0 % | 26,9 % | 50,1 % | -0,2 % |
| maison | 207 901 | 22,3 % | 24,4 % | 45,8 % | 3,0 % |
| maison, Ile-de-France | 17 430 | 17,5 % | 31,1 % | 55,1 % | 5,2 % |
| maison, hors Ile-de-France | 190 471 | 22,8 % | 23,8 % | 44,9 % | 2,7 % |
