"""Prix des ventes voisines, sur des ventes inventées."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from estimation_logement.voisins import coordonnees, prix_voisins

CIBLE = date(2022, 9, 15)  # photo du 1er septembre 2022 : ventes du 01/03/2021 au 01/03/2022


def calculer(ventes: list[tuple], k: int = 2) -> pd.DataFrame:
    """Chaque vente : (identifiant, date, prix au m2, latitude, type)."""
    df = pd.DataFrame(
        ventes, columns=["id_mutation", "date_mutation", "prix_m2", "latitude", "type_local"]
    ).assign(longitude=5.0)
    resultat = prix_voisins(df, k, 6, 12, pd.Timestamp("2022-07-01"))
    return resultat.set_index("id_mutation")


def test_seulement_les_k_plus_proches_du_meme_type() -> None:
    jour = date(2021, 12, 1)
    r = calculer(
        [
            ("cible", CIBLE, 9000, 45.0, "maison"),
            ("a_1_km", jour, 2000, 45.009, "maison"),
            ("a_2_km", jour, 3000, 45.018, "maison"),
            ("a_5_km", jour, 8000, 45.045, "maison"),
            ("appartement", jour, 7000, 45.0, "appartement"),
        ]
    )
    assert r.loc["cible", "m2_voisins"] == 2500
    assert r.loc["cible", "rayon_voisins"] == pytest.approx(2000, rel=0.01)
    assert list(r.index) == ["cible"]  # l'historique n'a pas de résultat


@pytest.mark.parametrize(
    ("jour", "visible"),
    [
        (date(2021, 2, 28), False),  # trop ancienne
        (date(2021, 3, 1), True),
        (date(2022, 3, 1), True),
        (date(2022, 3, 2), False),  # pas encore publiée
        (date(2022, 9, 1), False),  # meme mois
        (CIBLE, False),  # meme jour
        (date(2022, 10, 1), False),  # future
    ],
)
def test_seulement_les_ventes_deja_publiees(jour: date, visible: bool) -> None:
    # la vente voisine est au meme endroit : elle serait prise en premier si elle était visible
    r = calculer(
        [
            ("cible", CIBLE, 9000, 45.0, "maison"),
            ("voisine", jour, 5000, 45.0, "maison"),
            ("lointaine", date(2021, 12, 1), 2000, 46.0, "maison"),
        ],
        k=1,
    )
    assert r.loc["cible", "m2_voisins"] == (5000 if visible else 2000)


def test_le_prix_de_la_vente_elle_meme_n_a_aucun_effet() -> None:
    autres = [(f"v{i}", date(2021, 12, 1), 2000 + i, 45 + i / 100, "maison") for i in range(5)]
    a = calculer([("cible", CIBLE, 1000, 45.0, "maison"), *autres])
    b = calculer([("cible", CIBLE, 9000, 45.0, "maison"), *autres])
    pd.testing.assert_frame_equal(a, b)


def test_aucune_vente_publiee() -> None:
    r = calculer([("cible", CIBLE, 2000, 45.0, "maison")])
    assert r.loc["cible"].isna().all()


def test_distance_en_metres() -> None:
    # un degré de latitude : environ 111 km ; un degré de longitude à 60 degrés nord : la moitié
    p = coordonnees(pd.Series([0.0, 1.0, 60.0, 60.0]), pd.Series([0.0, 0.0, 0.0, 1.0]))
    assert np.linalg.norm(p[0] - p[1]) == pytest.approx(111_195, rel=0.001)
    assert np.linalg.norm(p[2] - p[3]) == pytest.approx(55_597, rel=0.001)
