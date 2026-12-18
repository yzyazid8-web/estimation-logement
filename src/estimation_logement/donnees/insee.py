"""Téléchargement des données communales de l'INSEE (revenus et parc de logements).

Seules des éditions publiées avant la première vente de l'apprentissage (juillet 2022) sont
utilisées : une estimation ne peut pas s'appuyer sur une information qui n'existait pas encore.
Les fichiers restent dans `data/insee/`, jamais versionné ; un journal note la source, la date de
publication, la date de téléchargement et la taille de chaque fichier (Licence Ouverte).
"""

import json
import urllib.request
from datetime import UTC, date, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from estimation_logement import DOSSIER_DONNEES

if TYPE_CHECKING:
    import duckdb

DOSSIER_INSEE = DOSSIER_DONNEES / "insee"
JOURNAL = "telechargements.json"

FICHIERS = {
    "revenus_2019": {
        "url": "https://www.insee.fr/fr/statistiques/fichier/6036907/indic-struct-distrib-revenu-2019-COMMUNES_csv.zip",
        "page": "https://www.insee.fr/fr/statistiques/6036907",
        "titre": "Revenus et pauvreté des ménages en 2019 (Filosofi), communes",
        "publie_le": date(2022, 1, 17),
        "geographie": "communes au 1er janvier 2020",
    },
    "logement_2018": {
        "url": "https://www.insee.fr/fr/statistiques/fichier/5395856/base-ccc-logement-2018.zip",
        "page": "https://www.insee.fr/fr/statistiques/5395856",
        "titre": "Logement en 2018 (recensement), communes",
        "publie_le": date(2021, 6, 30),
        "geographie": "communes au 1er janvier 2021",
    },
}


def chemin(nom: str, dossier: Path = DOSSIER_INSEE) -> Path:
    return dossier / f"{nom}.zip"


def telecharger(nom: str, dossier: Path = DOSSIER_INSEE) -> dict:
    """Télécharge un fichier s'il n'est pas déjà présent ; renvoie son entrée de journal."""
    dossier.mkdir(parents=True, exist_ok=True)
    source = FICHIERS[nom]
    cible = chemin(nom, dossier)
    if not cible.exists():
        partiel = cible.with_suffix(".partiel")
        # fichier écrit sous un autre nom, puis renommé : une coupure ne laisse pas de fichier tronqué
        requete = urllib.request.Request(str(source["url"]), headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(requete, timeout=120) as reponse, partiel.open("wb") as sortie:
            while bloc := reponse.read(1 << 20):
                sortie.write(bloc)
        partiel.replace(cible)
    return {
        "nom": nom,
        **{k: str(v) for k, v in source.items()},
        "fichier": cible.name,
        "octets": cible.stat().st_size,
        "date_fichier": datetime.fromtimestamp(cible.stat().st_mtime, UTC).isoformat(),
    }


def telecharger_tout(dossier: Path = DOSSIER_INSEE) -> list[dict]:
    journal = [telecharger(nom, dossier) for nom in FICHIERS]
    (dossier / JOURNAL).write_text(
        json.dumps(journal, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return journal


# variables communales tirées des deux fichiers ; une valeur absente (secret statistique, commune
# fusionnée, territoire non couvert) reste manquante
FICHIER_REVENUS = "revenus_2019/FILO2019_DISP_COM.csv"
FICHIER_LOGEMENT = "logement_2018/base-cc-logement-2018.CSV"


def extraire(dossier: Path = DOSSIER_INSEE) -> None:
    import zipfile

    for nom in FICHIERS:
        if not (dossier / nom).exists():
            zipfile.ZipFile(chemin(nom, dossier)).extractall(dossier / nom)


def charger_communes(con: "duckdb.DuckDBPyConnection", dossier: Path = DOSSIER_INSEE) -> None:
    """Crée la table `communes` : une ligne par code commune, variables INSEE fixes."""
    extraire(dossier)
    revenus = (dossier / FICHIER_REVENUS).as_posix()
    logement = (dossier / FICHIER_LOGEMENT).as_posix()

    def nombre(colonne: str) -> str:
        return f"try_cast({colonne} as double)"

    def part(numerateur: str, denominateur: str) -> str:
        return f"{numerateur} / nullif({denominateur}, 0)"

    con.execute(
        f"""
        create or replace table communes as
        with r as (
            select CODGEO as code_commune, {nombre("Q219")} as niveau_vie_median
            from read_csv('{revenus}', all_varchar = true)
        ), l as (
            select CODGEO as code_commune,
                {nombre("P18_LOG")} as log_, {nombre("P18_RP")} as rp,
                {nombre("P18_LOGVAC")} as vac, {nombre("P18_RSECOCC")} as rsec,
                {nombre("P18_MAISON")} as maison, {nombre("P18_RP_PROP")} as prop,
                {nombre("P18_RP_ACH19")} + {nombre("P18_RP_ACH45")} as ancien,
                {nombre("P18_RP_ACHTOT")} as achtot
            from read_csv('{logement}', all_varchar = true)
        )
        select
            coalesce(r.code_commune, l.code_commune) as code_commune,
            r.niveau_vie_median,
            l.log_ as logements,
            {part("l.vac", "l.log_")} as part_vacants,
            {part("l.rsec", "l.log_")} as part_residences_secondaires,
            {part("l.maison", "l.log_")} as part_maisons,
            {part("l.prop", "l.rp")} as part_proprietaires,
            {part("l.ancien", "l.achtot")} as part_avant_1946
        from r full join l using (code_commune)
        """
    )


if __name__ == "__main__":
    for entree in telecharger_tout():
        print(f"{entree['nom']} : {int(entree['octets']) / 1e6:.0f} Mo")
