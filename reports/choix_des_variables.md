# Choix des variables

Une variable n'est gardée que si elle réduit l'erreur dans chacun des découpages mesurés sur
l'apprentissage, avec un intervalle à 95 % qui ne contient pas 0. La validation et le test ne servent
pas à ce choix.

## Prix de l'immeuble et de la section cadastrale : gardés

Prix médian au m2 des ventes de la meme parcelle (l'immeuble d'un appartement), puis de la meme
section cadastrale (un quartier), pour le meme type de bien. Chacun est donné en écart au prix local
de la commune, avec le nombre de ventes sur lequel il repose. Comme le prix local : seulement les
ventes conclues de 18 à 6 mois avant. L'identifiant de la parcelle n'entre jamais dans le jeu.

Couverture sur l'apprentissage : au moins une vente dans la parcelle pour 70 % des appartements et
4 % des maisons ; au moins cinq ventes dans la section pour 89 % des appartements et 51 % des maisons.

| Entrainement | Mesure | Modèle | Avec | Sans | Écart [IC 95 %] |
|---|---|---|---:|---:|---|
| juil. à déc. 2022 | janv. à mars 2023 | LightGBM | 15,48 % | 16,94 % | -1,47 pt [-1,54 ; -1,40] |
| juil. à déc. 2022 | janv. à mars 2023 | XGBoost | 15,45 % | 16,91 % | -1,45 pt [-1,52 ; -1,37] |
| juil. 2022 à mars 2023 | avril à juin 2023 | LightGBM | 15,40 % | 16,98 % | -1,57 pt [-1,64 ; -1,50] |
| juil. 2022 à mars 2023 | avril à juin 2023 | XGBoost | 15,32 % | 16,84 % | -1,52 pt [-1,58 ; -1,44] |

Séparément, la parcelle apporte de 1,23 à 1,28 pt et la section de 0,89 à 0,95 pt. Les deux ensemble
font mieux que chacune seule dans les quatre cas. Le gain vient surtout des appartements (2,3 à
2,5 pts), beaucoup moins des maisons (0,2 à 0,3 pt).

## Prix des ventes voisines : gardé, avec 20 voisins

Prix médian au m2 des ventes les plus proches du meme type de bien, en écart au prix local de la
commune, et rayon qui les contient. Les voisins sont cherchés sans s'arreter aux limites de la commune
ou de la section. Toutes les ventes d'un mois voient la meme liste : les ventes conclues de 18 à 6 mois
avant le premier jour du mois.

Trois nombres de voisins comparés : 5, 10 et 20. Règle fixée avant la mesure : la plus faible erreur
moyenne sur les quatre cas. MdAPE moyen : 15,40 % sans, 15,30 % avec 5 voisins, 15,30 % avec 10,
15,25 % avec 20. Les prix de l'immeuble et de la section sont présents dans toutes les versions.

| Entrainement | Mesure | Modèle | Avec 20 voisins | Sans | Écart [IC 95 %] |
|---|---|---|---:|---:|---|
| juil. à déc. 2022 | janv. à mars 2023 | LightGBM | 15,29 % | 15,47 % | -0,18 pt [-0,23 ; -0,13] |
| juil. à déc. 2022 | janv. à mars 2023 | XGBoost | 15,27 % | 15,43 % | -0,16 pt [-0,22 ; -0,12] |
| juil. 2022 à mars 2023 | avril à juin 2023 | LightGBM | 15,24 % | 15,40 % | -0,16 pt [-0,20 ; -0,11] |
| juil. 2022 à mars 2023 | avril à juin 2023 | XGBoost | 15,21 % | 15,31 % | -0,10 pt [-0,14 ; -0,04] |

Gain modeste, surtout sur les maisons (0,2 à 0,3 pt, contre 0,1 pt au plus pour les appartements).
20 est le plus grand nombre essayé : un nombre plus élevé n'a pas été mesuré.

Corrigé après cette mesure : quand plus de 20 ventes d'un immeuble sont à la meme distance, le choix
entre elles dépendait de l'ordre des lignes et changeait d'une exécution à l'autre (20 % des
appartements, écart médian d'environ 2 % sur ce prix). Les ventes sont maintenant triées avant le
calcul. Les écarts du tableau n'ont pas été remesurés.

## Surface Carrez : gardée

Surface privative mesurée et déclarée dans l'acte, en écart à la surface fiscale de DVF. Elle est
renseignée pour 66 % des appartements et 3 % des maisons de l'apprentissage ; sinon la valeur reste
manquante. Au-delà d'un rapport de 3 entre les deux surfaces, elle est traitée comme une erreur de
saisie et ignorée.

| Entrainement | Mesure | Modèle | Avec | Sans | Écart [IC 95 %] |
|---|---|---|---:|---:|---|
| juil. à déc. 2022 | janv. à mars 2023 | LightGBM | 15,02 % | 15,22 % | -0,20 pt [-0,24 ; -0,16] |
| juil. à déc. 2022 | janv. à mars 2023 | XGBoost | 14,96 % | 15,16 % | -0,20 pt [-0,25 ; -0,15] |
| juil. 2022 à mars 2023 | avril à juin 2023 | LightGBM | 14,97 % | 15,18 % | -0,21 pt [-0,26 ; -0,18] |
| juil. 2022 à mars 2023 | avril à juin 2023 | XGBoost | 14,91 % | 15,14 % | -0,23 pt [-0,27 ; -0,19] |

Gain sur les appartements (0,3 à 0,4 pt), presque nul sur les maisons. Ces versions contiennent aussi
les variables de terrain ci-dessous ; sans elles, le gain est du meme ordre (0,20 à 0,25 pt).

## Nombre de parcelles et nature du terrain : écartés

Trois variables testées ensemble : nombre de parcelles vendues, surface de sol (batiment et cour),
surface de jardin et de terrain d'agrément.

| Entrainement | Mesure | Modèle | Avec | Sans | Écart [IC 95 %] |
|---|---|---|---:|---:|---|
| juil. à déc. 2022 | janv. à mars 2023 | LightGBM | 15,02 % | 15,07 % | -0,05 pt [-0,08 ; -0,00] |
| juil. à déc. 2022 | janv. à mars 2023 | XGBoost | 14,96 % | 15,05 % | -0,10 pt [-0,13 ; -0,04] |
| juil. 2022 à mars 2023 | avril à juin 2023 | LightGBM | 14,97 % | 15,00 % | -0,03 pt [-0,07 ; +0,01] |
| juil. 2022 à mars 2023 | avril à juin 2023 | XGBoost | 14,91 % | 14,98 % | -0,07 pt [-0,11 ; -0,03] |

L'erreur baisse dans les quatre cas, surtout sur les maisons (0,2 pt), mais un intervalle contient 0.
La règle n'est pas remplie : ces variables ne sont pas gardées.

## Variables de la commune (INSEE) : gardées

Sept variables fixes par commune, tirées d'éditions publiées avant la première vente de
l'apprentissage (juillet 2022) : niveau de vie médian (Filosofi 2019, publié en janvier 2022) ;
nombre de logements, parts de logements vacants, de résidences secondaires, de maisons, de
propriétaires et du parc construit avant 1946 (recensement 2018, publié en juin 2021). Au moins
99,2 % des ventes retrouvent leur commune ; les autres (surtout Guadeloupe et Guyane, absentes de
Filosofi) gardent une valeur manquante.

| Entrainement | Mesure | Modèle | Avec | Sans | Écart [IC 95 %] |
|---|---|---|---:|---:|---|
| juil. à déc. 2022 | janv. à mars 2023 | LightGBM | 16,91 % | 17,12 % | -0,21 pt [-0,25 ; -0,16] |
| juil. à déc. 2022 | janv. à mars 2023 | XGBoost | 16,86 % | 17,00 % | -0,14 pt [-0,20 ; -0,09] |
| juil. 2022 à mars 2023 | avril à juin 2023 | LightGBM | 16,91 % | 17,11 % | -0,21 pt [-0,26 ; -0,16] |
| juil. 2022 à mars 2023 | avril à juin 2023 | XGBoost | 16,81 % | 16,97 % | -0,16 pt [-0,21 ; -0,11] |

Gain dans les quatre cas, avec des réglages choisis sans ces variables, ce qui les désavantage.
Elles sont gardées.

## Tendance des prix du département : écartée

Évolution du prix médian au m2 (meme département, meme type de bien) entre les ventes de 18 à 12 mois
avant la vente et celles de 12 à 6 mois avant, seulement des ventes déjà publiées. Idée : indiquer au
modèle si le marché montait ou baissait.

Mesure : memes modèles et memes réglages, entrainés avec et sans la variable ; écart de MdAPE avec
moins sans, intervalle à 95 % par bootstrap apparié.

| Entrainement | Mesure | Modèle | Avec | Sans | Écart [IC 95 %] |
|---|---|---|---:|---:|---|
| juil. à déc. 2022 | janv. à mars 2023 | LightGBM | 17,20 % | 17,11 % | +0,09 pt [+0,05 ; +0,14] |
| juil. à déc. 2022 | janv. à mars 2023 | XGBoost | 17,11 % | 17,01 % | +0,11 pt [+0,06 ; +0,15] |
| juil. 2022 à mars 2023 | avril à juin 2023 | LightGBM | 17,18 % | 17,10 % | +0,08 pt [+0,05 ; +0,12] |
| juil. 2022 à mars 2023 | avril à juin 2023 | XGBoost | 17,09 % | 16,97 % | +0,12 pt [+0,07 ; +0,16] |

La variable dégrade légèrement l'erreur dans les quatre cas, alors que les réglages avaient été
choisis avec elle, et elle ne réduit pas la dérive du biais au fil des mois. Explication probable :
avec le délai de publication de DVF, elle décrit le marché d'il y a 6 à 18 mois, et indique encore
l'ancienne direction quand le marché se retourne. Elle est retirée.
