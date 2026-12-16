# Jeu de données et référence

## Ventes par période

Apprentissage : avril 2021 à juin 2022. Validation : second semestre 2022. Test verrouillé : 2023 à 2025. Janvier à mars 2021 servent seulement d'historique au prix local récent.

| Étape | historique | apprentissage | validation | test |
|---|---:|---:|---:|---:|
| ventes nettoyées | 213 626 | 1 291 615 | 500 532 | 2 302 075 |
| maisons de 1 ha de terrain au plus | 209 691 | 1 269 586 | 492 077 | 2 264 187 |
| prix au m² à moins de 5 fois la médiane | 205 395 | 1 248 578 | 484 505 | 2 224 990 |
| sans l'historique de début 2021 | 0 | 1 248 578 | 484 505 | 2 224 990 |

## Prix local récent

Prix médian au m² des ventes de la même commune et du même type de bien, sur les 12 mois précédant la vente (ventes strictement antérieures), ou du département quand la commune en compte moins de 10.

| Période | Ventes | Commune | Département | Aucun |
|---|---:|---:|---:|---:|
| apprentissage | 1 248 578 | 85,5 % | 14,5 % | 0,0 % |
| validation | 484 505 | 89,7 % | 10,3 % | 0,0 % |
| test | 2 224 990 | 87,2 % | 12,8 % | 0,0 % |

## Référence métier sur la validation

Prix estimé = prix local récent au m² × surface. MdAPE : erreur médiane en % ; PE10 et PE20 : part des estimations à moins de 10 % et 20 % du prix ; biais : erreur relative médiane (positive quand on surestime).

| Groupe | Ventes | MdAPE | PE10 | PE20 | Biais |
|---|---:|---:|---:|---:|---:|
| ensemble | 484 505 | 19,9 % | 26,8 % | 50,2 % | -2,4 % |
| appartement | 212 630 | 17,8 % | 29,8 % | 55,0 % | -2,4 % |
| appartement, hors Île-de-France | 158 501 | 19,4 % | 27,0 % | 51,2 % | -3,4 % |
| appartement, Île-de-France | 54 129 | 13,7 % | 38,0 % | 65,9 % | -0,3 % |
| maison | 271 875 | 21,8 % | 24,5 % | 46,5 % | -2,4 % |
| maison, hors Île-de-France | 246 641 | 22,5 % | 23,6 % | 45,3 % | -2,5 % |
| maison, Île-de-France | 25 234 | 16,3 % | 32,9 % | 58,6 % | -1,6 % |
