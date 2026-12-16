"""Mesures d'un estimateur immobilier, sur des exemples calculés à la main."""

import pytest

from estimation_logement.mesures import biais, mdape, pe, resume

VRAI = [100, 200, 300, 400]
ESTIME = [110, 180, 300, 520]  # erreurs : +10 %, -10 %, 0 %, +30 %


def test_mdape() -> None:
    assert mdape(VRAI, ESTIME) == pytest.approx(0.10)  # médiane de 10, 10, 0, 30 %


def test_pe() -> None:
    assert pe(VRAI, ESTIME, 0.10) == pytest.approx(0.75)
    assert pe(VRAI, ESTIME, 0.20) == pytest.approx(0.75)
    assert pe(VRAI, ESTIME, 0.30) == pytest.approx(1.0)


def test_biais_positif_quand_on_surestime() -> None:
    assert biais(VRAI, ESTIME) == pytest.approx(0.05)  # médiane de -10, 0, +10, +30 %
    assert biais([100, 100], [80, 90]) < 0


def test_resume() -> None:
    assert set(resume(VRAI, ESTIME)) == {"mdape", "pe10", "pe20", "biais"}
