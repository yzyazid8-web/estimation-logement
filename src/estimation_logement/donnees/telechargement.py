"""Téléchargement des fichiers DVF géolocalisés (Etalab), une année par fichier.

Les fichiers restent dans `data/`, jamais versionné. Un journal note la source, la date et la taille
de chaque fichier, comme le demande la Licence Ouverte (citer la source et la date).
"""

import json
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

from estimation_logement import DOSSIER_DONNEES

URL_DVF = "https://files.data.gouv.fr/geo-dvf/latest/csv/{annee}/full.csv.gz"
ANNEES = (2021, 2022, 2023, 2024, 2025)
JOURNAL = "telechargements.json"


def chemin_annee(annee: int, dossier: Path = DOSSIER_DONNEES) -> Path:
    return dossier / f"dvf_{annee}.csv.gz"


def telecharger_annee(annee: int, dossier: Path = DOSSIER_DONNEES) -> dict:
    """Télécharge une année si elle n'est pas déjà présente ; renvoie son entrée de journal."""
    dossier.mkdir(parents=True, exist_ok=True)
    cible = chemin_annee(annee, dossier)
    url = URL_DVF.format(annee=annee)
    if not cible.exists():
        partiel = cible.with_suffix(".partiel")
        # fichier écrit sous un autre nom, puis renommé : une coupure ne laisse pas de fichier tronqué
        with urllib.request.urlopen(url, timeout=120) as reponse, partiel.open("wb") as sortie:
            while bloc := reponse.read(1 << 20):
                sortie.write(bloc)
        partiel.replace(cible)
    return {
        "annee": annee,
        "url": url,
        "fichier": cible.name,
        "octets": cible.stat().st_size,
        "date_fichier": datetime.fromtimestamp(cible.stat().st_mtime, UTC).isoformat(),
    }


def telecharger_tout(dossier: Path = DOSSIER_DONNEES) -> list[dict]:
    journal = [telecharger_annee(annee, dossier) for annee in ANNEES]
    (dossier / JOURNAL).write_text(json.dumps(journal, indent=2), encoding="utf-8")
    return journal


if __name__ == "__main__":
    for entree in telecharger_tout():
        print(f"{entree['annee']} : {entree['octets'] / 1e6:.0f} Mo")
