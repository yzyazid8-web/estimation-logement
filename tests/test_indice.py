"""Indice des prix : actualisation des prix locaux, sans trimestre pas encore paru."""

from datetime import date

import duckdb
import pandas as pd
import pytest
from test_preparation import CIBLE, COLONNES, HISTOIRE, vente

from estimation_logement.donnees.indice import SERIES, coefficients, lire
from estimation_logement.preparation import construire
from estimation_logement.publication import dernier_trimestre_indice

TRIMESTRES = pd.period_range("2020Q1", "2025Q4", freq="Q")


def indice(valeurs: dict[str, float] | None = None) -> pd.DataFrame:
    """Indice à 100 partout, sauf les trimestres donnés."""
    df = pd.DataFrame(100.0, index=TRIMESTRES, columns=pd.MultiIndex.from_tuples(SERIES.values()))
    for trimestre, valeur in (valeurs or {}).items():
        df.loc[pd.Period(trimestre)] = valeur
    return df


@pytest.mark.parametrize(
    ("jour", "trimestre", "parution"),
    [
        # dates réelles de parution : un trimestre n'est jamais utilisé avant
        (date(2023, 7, 1), "2023Q1", date(2023, 5, 30)),
        (date(2023, 9, 30), "2023Q1", date(2023, 5, 30)),
        (date(2023, 10, 1), "2023Q2", date(2023, 9, 7)),
        (date(2024, 1, 1), "2023Q3", date(2023, 11, 30)),
        (date(2024, 4, 1), "2023Q4", date(2024, 2, 29)),
    ],
)
def test_trimestre_deja_paru(jour: date, trimestre: str, parution: date) -> None:
    assert dernier_trimestre_indice(jour) == pd.Period(trimestre)
    assert parution < jour


def test_coefficient() -> None:
    # 15 septembre 2022 : prix locaux de 2021, dernier trimestre connu T1 2022
    df = indice({"2021Q1": 80, "2021Q2": 90, "2021Q3": 110, "2021Q4": 120, "2022Q1": 130})
    k = coefficients(df, pd.Series([CIBLE]))
    assert list(k.coefficient) == pytest.approx([1.3] * 4)


def test_trimestres_pas_encore_parus_sans_effet() -> None:
    futur = indice({"2022Q2": 500, "2022Q3": 500, "2022Q4": 500, "2023Q1": 500})
    pd.testing.assert_frame_equal(
        coefficients(futur, pd.Series([CIBLE])), coefficients(indice(), pd.Series([CIBLE]))
    )


def test_indice_incomplet_refuse() -> None:
    with pytest.raises(ValueError, match="incomplet"):
        coefficients(indice().drop(pd.Period("2021Q2")), pd.Series([CIBLE]))
    with pytest.raises(ValueError, match="manquantes"):
        lire(b"<a><Series IDBANK='010567077'/></a>")


def test_prix_locaux_actualises_selon_la_zone_et_le_type() -> None:
    df = indice()
    df.loc[pd.Period("2022Q1"), (True, "appartement")] = 90
    df.loc[pd.Period("2022Q1"), (False, "appartement")] = 110
    paris = [
        vente(f"p{i}", date(2021, 9, 1), 2000, "75101", "75", parcelle="75101000AB0001")
        for i in range(10)
    ]
    con = duckdb.connect()
    con.execute(f"create table ventes ({COLONNES})")
    con.executemany(
        f"insert into ventes values ({', '.join(['?'] * 16)})",
        [
            *HISTOIRE,
            *paris,
            vente("province", CIBLE, 2100),
            vente("idf", CIBLE, 2200, "75101", "75", parcelle="75101000AB0001"),
        ],
    )
    construire(con, indice=df)
    lignes = con.execute(
        "select prix_m2_local, m2_parcelle, m2_section, prix / 50 from jeu order by prix"
    ).fetchall()
    assert lignes[0] == pytest.approx((2200, 2200, 2200, 2100))  # le prix payé ne change pas
    assert lignes[1] == pytest.approx((1800, 1800, 1800, 2200))
