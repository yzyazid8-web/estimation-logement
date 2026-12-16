# estimation-logement

**Estimating the price of a home in France from its characteristics, with a reliable price range,
even when the market turns.**

The model learns from public property sales ([DVF](https://www.data.gouv.fr/datasets/demandes-de-valeurs-foncieres-geolocalisees)),
then is tested on later years, as it would be in production: trained up to mid-2022, before the
rise in interest rates, and evaluated on 2023, 2024 and 2025.

> **Status: work in progress.** This README describes only what exists today.

## Roadmap

| Step | Content | Status |
|---|---|---|
| 0 | Foundation: tooling, CI, data privacy test | ✅ |
| 1 | DVF download, SQL cleaning (DuckDB), quality checks | ⏳ |
| 2 | Features, time-based split, market baseline | ⏳ |
| 3 | Linear model and tuned gradient boosting (XGBoost, LightGBM, CatBoost) | ⏳ |
| 4 | TabICLv2, a 2026 tabular foundation model | ⏳ |
| 5 | Model selection on validation, then the locked test set | ⏳ |
| 6 | Conformal price ranges, and their coverage over time | ⏳ |
| 7 | Explanations, errors by segment | ⏳ |

## Data and privacy

DVF is published by the French tax administration (DGFiP) under the Licence Ouverte 2.0, with two
conditions: no re-identification of the people involved, and no indexing of the data by search
engines. This repository therefore contains **no sale record and no trained model**: the code
downloads the data locally, and only aggregated results are published. A test in the CI fails if
a data or model file is ever committed.

## Development

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run poe check    # lint, format, type check, tests
```

## License

Code under the [Apache 2.0 license](LICENSE). Data: DVF, DGFiP, Licence Ouverte 2.0.
