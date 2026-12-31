# estimation-logement

**Estimating the price of a home in France from its characteristics, with a reliable price range,
even when the market turns.**

The model learns from public property sales ([DVF](https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees)),
then is tested on later years, as it would be in production: trained up to mid-2022, before the
rise in interest rates, and evaluated on 2023, 2024 and 2025.

> **Status: work in progress.** This README describes only what exists today.

## Data at a glance

**4.31 million sales of a single home** (2021-2025, 97 départements), out of 7.3 million recorded
transactions. Each cleaning rule and its effect per year are listed in the
[data quality report](reports/qualite_donnees.md).

![Median price per m2 by quarter](reports/figures/prix_m2_trimestre.png)

The market did turn after the 2022 rate rise, but moderately and unevenly: from the peak of Q3 2022
to Q4 2024, the median price per m2 fell by about 12 % in Ile-de-France, 8 % for houses elsewhere,
and 5 % for flats elsewhere, which recovered in 2025.

Two notebooks document the data work, in order:
[discovering the raw files](notebooks/01_decouverte_donnees.ipynb), which justifies each cleaning
rule, then [exploring the cleaned sales](notebooks/02_exploration_ventes.ipynb).

## Time-based split and market baseline

Models learn from April 2021 to June 2022, are tuned on the second half of 2022, and are tested
once, at the end, on 2023 to 2025. The test set is locked in the code: opening it requires an
explicit reason, and every opening is logged.

The baseline is what an agent would do without Machine Learning: the median price per m2 of the
same type of home sold in the same town over the previous 12 months, times the surface. On
validation, its median error is **19.9 %**, and half of its estimates fall within 20 % of the actual
price. Every model has to beat it. Details in the [dataset report](reports/jeu_de_donnees.md).

## Data and privacy

DVF is published by the French tax administration (DGFiP) under the Licence Ouverte 2.0, with two
conditions: no re-identification of the people involved, and no indexing of the data by search
engines. This repository therefore contains **no sale record and no trained model**: the code
downloads the data locally, and only aggregated results (counts, medians, quantiles over groups of
at least 100 sales) are published. Notebooks are committed without outputs. Tests in the CI fail
if a data file, a model file or a notebook output is ever committed.

## Development

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run nbstripout --install   # strips notebook outputs at commit time
uv run poe check              # lint, format, type check, tests

uv run poe telecharger        # DVF 2021-2025, about 540 MB, into data/
uv run poe nettoyer           # data/ventes.parquet and the data quality report
uv run poe preparer           # data/jeu.parquet, the time-based split and the baseline
uv sync --group eda           # Jupyter, to run the notebooks
```

## License

Code under the [Apache 2.0 license](LICENSE). Data: DVF, DGFiP, Licence Ouverte 2.0.
