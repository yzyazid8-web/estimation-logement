# Variables essayées puis écartées

Une variable n'est gardée que si elle réduit l'erreur dans chacun des découpages mesurés sur
l'apprentissage, avec un intervalle à 95 % qui ne contient pas 0. La validation et le test ne servent
pas à ce choix.

## Tendance des prix du département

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
