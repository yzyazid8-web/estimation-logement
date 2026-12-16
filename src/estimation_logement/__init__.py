"""Estimation du prix des logements en France à partir des ventes DVF."""

from pathlib import Path

# racine du dépôt, et dossier local des données (jamais versionné)
RACINE = Path(__file__).resolve().parents[2]
DOSSIER_DONNEES = RACINE / "data"
