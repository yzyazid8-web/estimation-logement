"""Prédiction conforme : quantile corrigé, bornes, groupes."""

import math

import numpy as np
import pandas as pd
import pytest

from estimation_logement.intervalles import (
    MIN_VENTES_GROUPE,
    appliquer,
    bornes,
    bornes_par_groupe,
    groupes,
    mesurer,
    partager,
    quantile_conforme,
)


def test_quantile_corrige_pour_n_fini() -> None:
    scores = np.arange(1.0, 10.0)  # 9 scores
    assert quantile_conforme(scores, 0.8) == 8.0  # rang ceil(10 x 0,8) = 8
    assert quantile_conforme(scores, 0.95) == math.inf  # trop peu de scores


def test_couverture_garantie_sur_des_ventes_echangeables() -> None:
    rng = np.random.default_rng(0)
    calibration, nouvelles = rng.standard_t(4, 5000), rng.standard_t(4, 50_000)
    for niveau in (0.8, 0.9):
        bas, haut = bornes(calibration, niveau)
        couverture = np.mean((nouvelles >= bas) & (nouvelles <= haut))
        assert couverture == pytest.approx(niveau, abs=0.02)


def test_bornes_suivent_un_biais() -> None:
    residus = np.random.default_rng(0).normal(0.1, 0.05, 10_000)  # estimations trop basses
    bas, haut = bornes(residus, 0.8)
    assert 0 < bas < 0.1 < haut


def test_petit_groupe_prend_les_bornes_de_l_ensemble() -> None:
    rng = np.random.default_rng(0)
    residus = rng.normal(0, 0.2, MIN_VENTES_GROUPE + 10)
    g = np.array(["grand"] * MIN_VENTES_GROUPE + ["petit"] * 10)
    table = bornes_par_groupe(residus, g, 0.8)
    assert "petit" not in table and "grand" in table
    bas, haut = appliquer(np.array([100.0, 100.0]), np.array(["petit", "inconnu"]), table)
    assert bas[0] == bas[1] == pytest.approx(100 * math.exp(table["ensemble"][0]))
    assert haut[0] > 100 > bas[0]


def test_groupes_et_mesures() -> None:
    df = pd.DataFrame({"type_local": ["Maison", "Appartement"], "code_departement": ["75", "13"]})
    assert groupes(df).tolist() == ["Maison, Ile-de-France", "Appartement, hors Ile-de-France"]
    r = mesurer(
        np.array([90.0, 150.0]),
        np.array([100.0, 100.0]),
        np.array([80.0, 80.0]),
        np.array([120.0, 120.0]),
    )
    assert r["couverture"] == 0.5 and r["au_dessus"] == 0.5 and r["largeur"] == pytest.approx(0.4)


def test_fourchette_proportionnelle_a_la_difficulte() -> None:
    table = {"ensemble": (-0.5, 0.5)}
    estime, g = np.array([100.0, 100.0]), np.array(["a", "b"])
    bas, haut = appliquer(estime, g, table, np.array([0.1, 0.4]))
    assert haut[0] - bas[0] < haut[1] - bas[1]
    assert haut[0] == pytest.approx(100 * math.exp(0.05))


def test_scores_normalises_couvrent_chaque_niveau_de_difficulte() -> None:
    rng = np.random.default_rng(0)
    echelle_c, echelle_n = rng.uniform(0.05, 0.5, 20_000), rng.uniform(0.05, 0.5, 50_000)
    calibration = rng.normal(0, 1, 20_000) * echelle_c
    nouvelles = rng.normal(0, 1, 50_000) * echelle_n
    bas, haut = bornes(calibration / echelle_c, 0.8)
    dedans = (nouvelles >= bas * echelle_n) & (nouvelles <= haut * echelle_n)
    for ici in (echelle_n < 0.15, echelle_n > 0.4):
        assert dedans[ici].mean() == pytest.approx(0.8, abs=0.02)


def test_partage_en_deux_moities_reproductible() -> None:
    a = partager(11)
    assert a.sum() == 5 and (a == partager(11)).all()
