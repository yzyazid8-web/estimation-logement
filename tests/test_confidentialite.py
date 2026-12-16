"""Aucune donnée DVF ni aucun modèle entraîné ne doit entrer dans le dépôt.

Les conditions de la DGFiP interdisent de permettre la réidentification des personnes : les ventes
restent sur la machine qui les télécharge. TabICLv2 garde ses exemples d'entraînement, donc un
modèle entraîné contient lui aussi des ventes.
"""

import subprocess
from pathlib import Path

import pytest

from estimation_logement import RACINE

# extensions de fichiers de données et de modèles
EXTENSIONS_INTERDITES = (
    ".csv",
    ".gz",
    ".zip",
    ".parquet",
    ".duckdb",
    ".db",
    ".joblib",
    ".pkl",
    ".pt",
    ".safetensors",
)
# dossiers réservés aux données et aux modèles locaux
DOSSIERS_INTERDITS = ("data/", "models/")


def fichiers_interdits(chemins: list[str]) -> list[str]:
    """Chemins qui ressemblent à des données ou à des modèles."""
    return [
        c
        for c in chemins
        if c.lower().endswith(EXTENSIONS_INTERDITES) or c.startswith(DOSSIERS_INTERDITS)
    ]


def fichiers_suivis() -> list[str]:
    """Fichiers suivis par Git ; le test est ignoré hors d'un dépôt Git."""
    try:
        sortie = subprocess.run(
            ["git", "ls-files"], cwd=RACINE, capture_output=True, text=True, check=True
        )
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("pas encore de dépôt Git")
    return sortie.stdout.splitlines()


def test_aucune_donnee_ni_modele_suivi() -> None:
    interdits = fichiers_interdits(fichiers_suivis())
    assert interdits == [], f"fichiers à retirer du dépôt : {interdits}"


def test_detection_des_fichiers_interdits() -> None:
    chemins = [
        "README.md",
        "src/estimation_logement/__init__.py",
        "uv.lock",
        "data/2023.csv.gz",
        "ventes.PARQUET",
        "models/tabicl.pkl",
        "notes/extrait.csv",
    ]
    assert fichiers_interdits(chemins) == [
        "data/2023.csv.gz",
        "ventes.PARQUET",
        "models/tabicl.pkl",
        "notes/extrait.csv",
    ]


def test_gitignore_exclut_donnees_et_modeles() -> None:
    lignes = Path(RACINE / ".gitignore").read_text(encoding="utf-8").splitlines()
    for motif in ("/data/", "/models/", "*.parquet", "*.duckdb"):
        assert motif in lignes, f"{motif} manque dans .gitignore"
