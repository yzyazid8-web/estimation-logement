"""Indice Notaires-INSEE des prix des logements anciens, pour actualiser les prix locaux."""

import json
import urllib.request
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from estimation_logement import DOSSIER_DONNEES
from estimation_logement.publication import dernier_trimestre_indice, derniere_vente_publiee

# séries corrigées des variations saisonnières : (en Ile-de-France, type de bien)
# l'outre-mer n'a pas d'indice propre : on y applique celui de la province
SERIES = {
    "010567077": (True, "appartement"),
    "010567091": (True, "maison"),
    "010567063": (False, "appartement"),
    "010567075": (False, "maison"),
}
URL = (
    "https://bdm.insee.fr/series/sdmx/data/SERIES_BDM/" + "+".join(SERIES) + "?startPeriod=2020-Q1"
)
FICHIER = DOSSIER_DONNEES / "insee" / "indice_prix.xml"
TRIMESTRES_FENETRE = 4  # les prix locaux couvrent les 12 derniers mois publiés


def telecharger(fichier: Path = FICHIER) -> None:
    """Télécharge les quatre séries si elles ne sont pas déjà présentes."""
    if fichier.exists():
        return
    fichier.parent.mkdir(parents=True, exist_ok=True)
    requete = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(requete, timeout=120) as reponse:
        contenu = reponse.read()
    lire(contenu)  # un fichier incomplet n'est jamais enregistré
    fichier.write_bytes(contenu)
    journal = {
        "titre": "Indice des prix des logements anciens, séries CVS (Notaires-INSEE)",
        "url": URL,
        "octets": len(contenu),
        "date_fichier": datetime.now(UTC).isoformat(),
    }
    fichier.with_suffix(".json").write_text(
        json.dumps(journal, indent=2, ensure_ascii=False), encoding="utf-8"
    )


def lire(contenu: bytes) -> pd.DataFrame:
    """Une ligne par trimestre, une colonne par (Ile-de-France, type de bien)."""
    colonnes = {}
    for serie in ET.fromstring(contenu).iter():
        cle = SERIES.get(serie.get("IDBANK", ""))
        if cle is not None:
            colonnes[cle] = pd.Series(
                {
                    pd.Period(str(o.get("TIME_PERIOD")).replace("-", ""), freq="Q"): float(
                        str(o.get("OBS_VALUE"))
                    )
                    for o in serie
                }
            )
    if len(colonnes) != len(SERIES):
        raise ValueError("séries INSEE manquantes dans le fichier de l'indice")
    return pd.DataFrame(colonnes).sort_index()


def coefficients(indice: pd.DataFrame, jours: pd.Series) -> pd.DataFrame:
    """Dernier trimestre connu, divisé par la moyenne des 4 trimestres des prix locaux."""
    lignes = []
    for jour in pd.to_datetime(jours).unique():
        j = pd.Timestamp(jour).date()
        connu = indice[indice.index == dernier_trimestre_indice(j)]
        fin = pd.Period(derniere_vente_publiee(j), freq="Q")
        fenetre = indice.loc[fin - (TRIMESTRES_FENETRE - 1) : fin]
        utilises = pd.concat([connu, fenetre])
        if len(utilises) != TRIMESTRES_FENETRE + 1 or utilises.isna().any(axis=None):
            raise ValueError(f"indice incomplet pour les prix locaux du {j}")
        for idf, type_local in SERIES.values():
            serie = (idf, type_local)
            valeur = float(connu[serie].iloc[0] / fenetre[serie].mean())
            lignes.append((j, idf, type_local, valeur))
    return pd.DataFrame(lignes, columns=["date_mutation", "idf", "type_local", "coefficient"])


if __name__ == "__main__":
    telecharger()
    print(f"indice des prix : {FICHIER.stat().st_size / 1e3:.0f} Ko")
