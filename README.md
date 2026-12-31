# estimation-logement

**Estimating the price of a home in France from its characteristics, with a reliable price range,
even when the market turns.**

The model learns from public property sales ([DVF](https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees))
and is evaluated as it would run in production: it only sees sales that were already published on
the day of the estimate, and it is tested on later periods, after the 2022 rise in interest rates.

> **Status:** gradient boosting models and the price range are set on the validation period
> (second half of 2023). TabICLv2, a tabular foundation model, is the last candidate to measure
> before the one-time evaluation on the locked test set (2024-2025).

## Results on validation

371 432 sales from the second half of 2023, never used for training or tuning.

| | Market baseline | Model (LightGBM) |
|---|---:|---:|
| Median error (MdAPE) | 20.5 % | **15.6 %** |
| Estimates within 10 % of the price | 26.4 % | **34.5 %** |
| Estimates within 20 % of the price | 49.0 % | **59.8 %** |
| Median bias | +2.3 % | **+1.1 %** |

| Price range | Target | Actual prices inside | Median width |
|---|---:|---:|---:|
| 80 % range | 80 % | **79.9 %** | 63 % of the estimate |
| 90 % range | 90 % | **90.1 %** | 86 % of the estimate |

The range adapts to each sale: its median width goes from 38 % of the estimate for the easiest
fifth of sales to 108 % for the hardest, and coverage stays between 77.6 % and 82.3 % in every
fifth. A range of the same width for everyone would cover only 60 % of the hardest sales.

## How it works

**1. Only what was known on the day.** DVF is published twice a year, with a delay of 4 to 10 months.
The model is retrained at each publication and only estimates sales concluded afterwards; local
prices use the same calendar. Recent local prices are brought up to date with the Notaires-INSEE
price index, which is published faster.

**2. A time-based split.** Training from July 2022 to June 2023 (with October to December 2022 for
tuning), validation on the second half of 2023, and a test set on 2024 and 2025 that is locked in
the code: opening it requires an explicit reason, and every opening is logged.

**3. A baseline to beat.** What an agent would do without Machine Learning: the median price per m2
of the same type of home in the same town over the last 12 published months, times the surface.

**4. Features chosen on training data only.** Each candidate feature is kept only if it lowers the
error in every split measured on training data, with a 95 % confidence interval that excludes 0:
recent prices in the same building and cadastral section, the 20 nearest sales, the Carrez surface,
and town statistics from INSEE. Other candidates (number of parcels, type of land, trend of
department prices) were measured and dropped. Details in the
[feature report](reports/choix_des_variables.md).

**5. Model selection with a rule fixed in advance.** Ridge, XGBoost, LightGBM and CatBoost, tuned
with Optuna on the same budget, with two targets (log price, or gap to the baseline). The rule: the
lowest MdAPE, or a simpler model if the difference is not significant (paired bootstrap). All
gradient boosting models land within 0.1 point of each other; LightGBM, the simplest of them, is
kept. A leakage check trains the model on shuffled prices: its error rises to 43.8 %. Details in the
[model report](reports/modeles.md).

**6. A price range by conformal prediction.** At each publication, a second model is trained without
the last 3 published months, and its errors on those months set the bounds. A small model learns
how hard each sale is to estimate (isolated house or flat in a busy building), so the range narrows
for easy sales and widens for hard ones, with the same coverage guarantee
([Lei et al., 2018](https://arxiv.org/abs/1604.04173)). Details in the
[price range report](reports/intervalles.md).

## Limits

- The model ages between two publications: its error rises from 14.7 % in July to 16.4 % in
  December 2023, and the coverage of the 80 % range falls to 78.6 %.
- The range is honest but wide for country houses: their characteristics in DVF say little about
  the condition of the property.
- These figures come from validation, which was used to choose the model and the range. Only the
  test set will give an unbiased measure.

## Data at a glance

**4.31 million sales of a single home** (2021-2025, 97 départements), out of 7.3 million recorded
transactions. Each cleaning rule and its effect per year are listed in the
[data quality report](reports/qualite_donnees.md), and the split and baseline in the
[dataset report](reports/jeu_de_donnees.md).

![Median price per m2 by quarter](reports/figures/prix_m2_trimestre.png)

The market did turn after the 2022 rate rise, but moderately and unevenly: from the peak of Q3 2022
to Q4 2024, the median price per m2 fell by about 12 % in Ile-de-France, 8 % for houses elsewhere,
and 5 % for flats elsewhere, which recovered in 2025.

Two notebooks document the data work, in order:
[discovering the raw files](notebooks/01_decouverte_donnees.ipynb), which justifies each cleaning
rule, then [exploring the cleaned sales](notebooks/02_exploration_ventes.ipynb).

## Data and privacy

DVF is published by the French tax administration (DGFiP) under the Licence Ouverte 2.0, with two
conditions: no re-identification of the people involved, and no indexing of the data by search
engines. This repository therefore contains **no sale record and no trained model**: the code
downloads the data locally, and only aggregated results are published. Notebooks are committed
without outputs. Tests in the CI fail if a data file, a model file or a notebook output is ever
committed.

## Development

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run nbstripout --install   # strips notebook outputs at commit time
uv run poe check              # lint, format, type check, tests

uv run poe telecharger        # DVF 2021-2025, about 540 MB, into data/
uv run poe telecharger-insee  # town statistics
uv run poe telecharger-indice # Notaires-INSEE price index
uv run poe nettoyer           # data/ventes.parquet and the data quality report
uv run poe preparer           # data/jeu.parquet, the time-based split and the baseline
uv run poe comparer           # model comparison, about 3 hours on CPU, resumable
uv run poe intervalles        # price range, about 5 minutes
uv sync --group eda           # Jupyter, to run the notebooks
```

## License

Code under the [Apache 2.0 license](LICENSE). Data: DVF (DGFiP, Licence Ouverte 2.0), INSEE and
Notaires-INSEE index (Licence Ouverte 2.0).
