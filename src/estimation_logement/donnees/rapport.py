"""Nettoyage complet et rapport de qualité (comptes agrégés, publiables).

Produit `data/ventes.parquet` (local, jamais versionné) et `reports/qualite_donnees.md`, qui ne
contient que des nombres de ventes par étape et par année.
"""

import json
from collections import defaultdict
from pathlib import Path

import duckdb

from estimation_logement import DOSSIER_DONNEES, RACINE
from estimation_logement.donnees.nettoyage import nettoyer
from estimation_logement.donnees.telechargement import ANNEES, JOURNAL, chemin_annee

RAPPORT = RACINE / "reports" / "qualite_donnees.md"


def tableau_markdown(comptes: list[tuple]) -> str:
    annees = sorted({a for _, _, a, _ in comptes})
    par_etape: dict[tuple[int, str], dict[int, int]] = defaultdict(dict)
    for i, nom, annee, n in comptes:
        par_etape[(i, nom)][annee] = n
    entete = "| Étape | " + " | ".join(str(a) for a in annees) + " | Total |"
    separation = "|---|" + "---:|" * (len(annees) + 1)
    lignes = [entete, separation]
    for (i, nom), valeurs in sorted(par_etape.items()):
        cellules = [f"{valeurs.get(a, 0):,}".replace(",", " ") for a in annees]
        total = f"{sum(valeurs.values()):,}".replace(",", " ")
        lignes.append(f"| {i}. {nom} | " + " | ".join(cellules) + f" | {total} |")
    return "\n".join(lignes)


def ecrire_rapport(comptes: list[tuple], journal: list[dict], chemin: Path = RAPPORT) -> None:
    sources = "\n".join(
        f"- {e['annee']} : `{e['url']}`, {e['octets'] / 1e6:.0f} Mo, téléchargé le {e['date_fichier'][:10]}"
        for e in journal
    )
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(
        "# Qualité des données DVF\n\n"
        "Nombre de mutations restantes après chaque règle de nettoyage, par année de vente. "
        "Chaque ligne applique sa règle en plus des précédentes.\n\n"
        f"{tableau_markdown(comptes)}\n\n"
        "## Sources\n\n"
        "DVF géolocalisées, DGFiP et Etalab, Licence Ouverte 2.0.\n\n"
        f"{sources}\n",
        encoding="utf-8",
    )


def main() -> None:
    fichiers = [chemin_annee(a) for a in ANNEES]
    manquants = [f.name for f in fichiers if not f.exists()]
    if manquants:
        raise SystemExit(f"fichiers absents, lancer d'abord `poe telecharger` : {manquants}")
    journal = json.loads((DOSSIER_DONNEES / JOURNAL).read_text(encoding="utf-8"))
    # machine de 8 Go : DuckDB déborde sur le disque au-delà de 4 Go
    con = duckdb.connect(
        config={"memory_limit": "4GB", "temp_directory": (DOSSIER_DONNEES / "tmp").as_posix()}
    )
    comptes = nettoyer(con, fichiers)
    sortie = (DOSSIER_DONNEES / "ventes.parquet").as_posix()
    con.execute(f"copy ventes to '{sortie}' (format parquet)")
    ecrire_rapport(comptes, journal)
    print(con.execute("select annee, count(*) from ventes group by 1 order by 1").fetchall())


if __name__ == "__main__":
    main()
