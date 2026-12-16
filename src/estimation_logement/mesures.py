"""Mesures d'un estimateur immobilier, comme celles des évaluateurs d'AVM."""

import numpy as np
import numpy.typing as npt

Tableau = npt.ArrayLike


def erreurs_relatives(vrai: Tableau, estime: Tableau) -> np.ndarray:
    vrai_ = np.asarray(vrai, dtype=float)
    return (np.asarray(estime, dtype=float) - vrai_) / vrai_


def mdape(vrai: Tableau, estime: Tableau) -> float:
    return float(np.median(np.abs(erreurs_relatives(vrai, estime))))


def pe(vrai: Tableau, estime: Tableau, seuil: float) -> float:
    return float(np.mean(np.abs(erreurs_relatives(vrai, estime)) <= seuil))


def biais(vrai: Tableau, estime: Tableau) -> float:
    return float(np.median(erreurs_relatives(vrai, estime)))


def resume(vrai: Tableau, estime: Tableau) -> dict[str, float]:
    return {
        "mdape": mdape(vrai, estime),
        "pe10": pe(vrai, estime, 0.10),
        "pe20": pe(vrai, estime, 0.20),
        "biais": biais(vrai, estime),
    }
