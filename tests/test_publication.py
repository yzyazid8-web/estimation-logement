"""Calendrier de publication de DVF : aucune vente utilisée avant sa publication."""

from datetime import date, timedelta

import pandas as pd
import pytest

from estimation_logement.publication import derniere_vente_publiee, dernieres_ventes_publiees


@pytest.mark.parametrize(
    ("jour", "attendu"),
    [
        (date(2023, 1, 1), date(2022, 6, 30)),
        (date(2023, 4, 30), date(2022, 6, 30)),  # la mise à jour d'avril ne compte pas encore
        (date(2023, 5, 1), date(2022, 12, 31)),
        (date(2023, 10, 31), date(2022, 12, 31)),  # celle d'octobre non plus
        (date(2023, 11, 1), date(2023, 6, 30)),
        (date(2023, 12, 31), date(2023, 6, 30)),
    ],
)
def test_derniere_vente_publiee(jour: date, attendu: date) -> None:
    assert derniere_vente_publiee(jour) == attendu


def test_toujours_au_moins_quatre_mois_de_retard_et_jamais_de_retour_en_arriere() -> None:
    jours = [date(2022, 1, 1) + timedelta(days=i) for i in range(4 * 365)]
    connues = [derniere_vente_publiee(j) for j in jours]
    retards = [(j - c).days for j, c in zip(jours, connues, strict=True)]
    assert min(retards) >= 120 and max(retards) <= 305
    assert connues == sorted(connues)


def test_meme_regle_pour_une_colonne() -> None:
    dates = pd.Series([date(2023, 5, 1), date(2023, 11, 1), date(2023, 5, 1)], index=[7, 3, 9])
    attendu = pd.Series(pd.to_datetime(["2022-12-31", "2023-06-30", "2022-12-31"]), index=[7, 3, 9])
    pd.testing.assert_series_equal(
        dernieres_ventes_publiees(dates), attendu, check_dtype=False, check_names=False
    )
