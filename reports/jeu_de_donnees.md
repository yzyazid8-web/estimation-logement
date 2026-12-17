# Jeu de données et référence

## Ventes par période

Apprentissage : octobre 2021 à juin 2022, dont avril à juin 2022 pour le réglage des hyperparamètres. Validation : second semestre 2022, pour choisir le modèle. Test verrouillé : 2023 à 2025. Janvier à septembre 2021 servent seulement d'historique au prix local récent.

| Étape | historique | apprentissage | validation | test |
|---|---:|---:|---:|---:|
| ventes nettoyées | 772 339 | 732 902 | 500 532 | 2 302 075 |
| maisons de 1 ha de terrain au plus | 759 025 | 720 252 | 492 077 | 2 264 187 |
| prix au m2 à moins de 5 fois la médiane | 745 768 | 707 672 | 484 399 | 2 224 467 |
| sans l'historique de début 2021 | 0 | 707 672 | 484 399 | 2 224 467 |

## Prix local récent

Prix médian au m2 des ventes de la meme commune et du meme type de bien, conclues de 18 à 6 mois avant la vente : DVF est publié avec plusieurs mois de retard, une estimation ne connait donc pas les ventes les plus récentes. Médiane du département quand la commune en compte moins de 10.

| Période | Ventes | Commune | Département | Aucun |
|---|---:|---:|---:|---:|
| apprentissage | 707 672 | 82,7 % | 17,3 % | 0,0 % |
| validation | 484 399 | 90,1 % | 9,9 % | 0,0 % |
| test | 2 224 467 | 87,5 % | 12,5 % | 0,0 % |

## Référence métier sur la validation

Prix estimé = prix local récent au m2 × surface. MdAPE : erreur médiane en % ; PE10 et PE20 : part des estimations à moins de 10 % et 20 % du prix ; biais : erreur relative médiane (positive quand on surestime).

| Groupe | Ventes | MdAPE | PE10 | PE20 | Biais |
|---|---:|---:|---:|---:|---:|
| ensemble | 484 399 | 20,6 % | 25,5 % | 48,7 % | -5,8 % |
| appartement | 212 615 | 18,4 % | 28,8 % | 53,6 % | -5,0 % |
| appartement, Ile-de-France | 54 125 | 13,9 % | 37,8 % | 65,6 % | -1,0 % |
| appartement, hors Ile-de-France | 158 490 | 20,2 % | 25,7 % | 49,5 % | -7,0 % |
| maison | 271 784 | 22,6 % | 23,0 % | 44,8 % | -6,6 % |
| maison, Ile-de-France | 25 236 | 16,6 % | 32,1 % | 58,1 % | -4,6 % |
| maison, hors Ile-de-France | 246 548 | 23,3 % | 22,1 % | 43,5 % | -6,9 % |
