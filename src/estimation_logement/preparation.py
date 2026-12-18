"""Jeu de données pour l'estimation : périmètre, ventes de marché, prix local récent, périodes."""

import json
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb
import pandas as pd

from estimation_logement import DOSSIER_DONNEES, RACINE
from estimation_logement.voisins import prix_voisins

# périodes, bornes de début incluses
# l'historique couvre les 18 mois dont a besoin la première vente de l'apprentissage
DEBUT_HISTORIQUE = date(2021, 1, 1)  # sert seulement d'historique aux variables de marché
DEBUT_APPRENTISSAGE = date(2022, 7, 1)
DEBUT_REGLAGE = date(2023, 4, 1)  # fin de l'apprentissage : réglage des hyperparamètres
DEBUT_VALIDATION = date(2023, 7, 1)
DEBUT_TEST = date(2024, 1, 1)

# périmètre et ventes de marché
TERRAIN_MAX_MAISON_M2 = 10_000  # au-delà : exploitations agricoles, hors périmètre "logement"
ECART_MAX_MEDIANE = 5  # prix au m2 gardé entre médiane / 5 et médiane x 5 (département, type)

# variables de marché : seulement les ventes déjà publiées à la date de la vente
DELAI_PUBLICATION_MOIS = 6  # DVF est publié avec environ 6 mois de retard en moyenne
FENETRE_MOIS = 12
MIN_VENTES_LOCALES = 10
# identifiant de parcelle : commune (5 caractères), préfixe (3), section (2), numéro (4)
LONGUEUR_SECTION = 10
VOISINS = 20  # nombre de ventes voisines

JEU = DOSSIER_DONNEES / "jeu.parquet"
JOURNAL_TEST = RACINE / "reports" / "journal_test.md"


def periode(colonne: str = "date_mutation") -> str:
    """Expression SQL qui range une vente dans sa période."""
    return (
        f"case when {colonne} < date '{DEBUT_APPRENTISSAGE}' then 'historique' "
        f"when {colonne} < date '{DEBUT_VALIDATION}' then 'apprentissage' "
        f"when {colonne} < date '{DEBUT_TEST}' then 'validation' else 'test' end"
    )


COLONNES_COMMUNES = (
    "niveau_vie_median", "logements", "part_vacants", "part_residences_secondaires",
    "part_maisons", "part_proprietaires", "part_avant_1946",
)  # fmt: skip


def construire(
    con: duckdb.DuckDBPyConnection, ventes: str = "ventes"
) -> list[tuple[str, str, int]]:
    """Construit la table `jeu` à partir de la table ou vue `ventes` ; renvoie (étape, période, n).

    Les variables INSEE viennent de la table `communes` si elle existe (sinon elles restent vides).
    """
    tables = {
        t for (t,) in con.execute("select table_name from information_schema.tables").fetchall()
    }
    if "communes" not in tables:
        colonnes = ", ".join(f"{c} double" for c in COLONNES_COMMUNES)
        con.execute(f"create table communes (code_commune varchar, {colonnes})")
    con.execute(
        f"create or replace table etape_periode as "
        f"select *, prix / surface as prix_m2, {periode()} as periode from {ventes}"
    )
    comptes = compter(con, "ventes nettoyées", "etape_periode")

    # périmètre : une caractéristique connue avant la vente, utilisable aussi en production
    con.execute(
        f"create or replace table etape_perimetre as select * from etape_periode "
        f"where not (type_local = 'maison' and surface_terrain > {TERRAIN_MAX_MAISON_M2})"
    )
    comptes += compter(con, "maisons de 1 ha de terrain au plus", "etape_perimetre")

    # ventes de marché : médianes de référence calculées sur l'apprentissage seulement
    con.execute(
        "create or replace table medianes_reference as "
        "select code_departement, type_local, median(prix_m2) as mediane "
        "from etape_perimetre where periode = 'apprentissage' group by all"
    )
    con.execute(
        f"create or replace table etape_marche as select e.* from etape_perimetre e "
        f"join medianes_reference r using (code_departement, type_local) "
        f"where e.prix_m2 between r.mediane / {ECART_MAX_MEDIANE} and r.mediane * {ECART_MAX_MEDIANE}"
    )
    comptes += compter(
        con, f"prix au m2 à moins de {ECART_MAX_MEDIANE} fois la médiane", "etape_marche"
    )

    # prix local récent : ventes publiées au moment de la vente, sur 12 mois (de 18 à 6 mois avant)
    debut = DELAI_PUBLICATION_MOIS + FENETRE_MOIS
    fenetre = (
        f"order by date_mutation range between interval {debut} months preceding "
        f"and interval {DELAI_PUBLICATION_MOIS} months preceding"
    )
    departement = "partition by code_departement, type_local"
    parcelle = "partition by id_parcelle, type_local"
    section = f"partition by left(id_parcelle, {LONGUEUR_SECTION}), type_local"
    con.execute(
        f"""
        create or replace table etape_local as
        select *,
            median(prix_m2) over (partition by code_commune, type_local {fenetre}) as m2_commune,
            count(*) over (partition by code_commune, type_local {fenetre}) as n_commune,
            median(prix_m2) over ({departement} {fenetre}) as m2_departement,
            count(*) over ({departement} {fenetre}) as n_departement,
            -- plus près que la commune : la parcelle (l'immeuble d'un appartement), puis la section
            -- cadastrale (un quartier) ; memes ventes publiées, meme fenetre
            median(prix_m2) over ({parcelle} {fenetre}) as m2_parcelle,
            count(*) over ({parcelle} {fenetre}) as ventes_parcelle,
            median(prix_m2) over ({section} {fenetre}) as m2_section,
            count(*) over ({section} {fenetre}) as ventes_section
        from etape_marche
        """
    )
    # ventes les plus proches, sans s'arreter aux limites de la commune ou de la section
    # ordre fixe : dans un immeuble, plus de VOISINS ventes peuvent etre à la meme distance, et le choix
    # entre elles dépendrait sinon de l'ordre des lignes, donc de l'exécution
    ventes_marche = con.execute(
        "select id_mutation, date_mutation, type_local, latitude, longitude, prix_m2 "
        "from etape_marche order by date_mutation, id_mutation"
    ).df()
    proches = prix_voisins(
        ventes_marche,
        VOISINS,
        DELAI_PUBLICATION_MOIS,
        FENETRE_MOIS,
        pd.Timestamp(DEBUT_APPRENTISSAGE),
    )
    con.register("voisins", proches)
    con.execute(
        f"""
        create or replace table jeu as
        select
            date_mutation, annee, periode, prix, ln(prix) as log_prix,
            type_local, surface, pieces, surface_terrain, nb_dependances, nombre_lots,
            surface_carrez,
            code_departement, latitude, longitude,
            case when n_commune >= {MIN_VENTES_LOCALES} then m2_commune
                 when n_departement >= {MIN_VENTES_LOCALES} then m2_departement end as prix_m2_local,
            case when n_commune >= {MIN_VENTES_LOCALES} then 'commune'
                 when n_departement >= {MIN_VENTES_LOCALES} then 'departement' end as source_local,
            n_commune as ventes_locales_commune,
            -- l'identifiant de la parcelle n'entre jamais dans le jeu, seulement ces agrégats
            m2_parcelle, ventes_parcelle, m2_section, ventes_section,
            m2_voisins, rayon_voisins,
            {", ".join(f"c.{x}" for x in COLONNES_COMMUNES)}
        from etape_local
        left join communes c using (code_commune)
        left join voisins using (id_mutation)
        where periode <> 'historique'
        """
    )
    comptes += compter(con, "sans l'historique (janvier 2021 à juin 2022)", "jeu")
    return comptes


def compter(con: duckdb.DuckDBPyConnection, etape: str, table: str) -> list[tuple[str, str, int]]:
    lignes = con.execute(f"select periode, count(*) from {table} group by periode").fetchall()
    return [(etape, p, n) for p, n in lignes]


def charger(
    periode_voulue: str, ouvrir_test: bool = False, motif: str = ""
) -> duckdb.DuckDBPyRelation:
    """Lit une période du jeu. Le test est verrouillé : il faut l'ouvrir explicitement, avec un motif,
    et chaque ouverture est notée dans le journal publié."""
    if periode_voulue not in ("apprentissage", "validation", "test"):
        raise ValueError(f"période inconnue : {periode_voulue}")
    if periode_voulue == "test":
        if not (ouvrir_test and motif):
            raise PermissionError(
                "le test est verrouillé : ouvrir_test=True et un motif sont requis"
            )
        noter_ouverture_test(motif)
    con = duckdb.connect()
    return con.sql(
        f"select * from read_parquet('{JEU.as_posix()}') where periode = '{periode_voulue}'"
    )


def noter_ouverture_test(motif: str, journal: Path = JOURNAL_TEST) -> None:
    journal.parent.mkdir(parents=True, exist_ok=True)
    if not journal.exists():
        journal.write_text(
            "# Journal des ouvertures du test\n\nLe test n'est ouvert qu'une fois les choix arretés "
            "sur la validation. Chaque ouverture est notée ici.\n\n",
            encoding="utf-8",
        )
    instant = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    with journal.open("a", encoding="utf-8") as f:
        f.write(f"- {instant} : {motif}\n")


def main() -> None:
    from estimation_logement.donnees.insee import charger_communes
    from estimation_logement.reference import ecrire_rapport

    con = duckdb.connect(
        config={"memory_limit": "4GB", "temp_directory": (DOSSIER_DONNEES / "tmp").as_posix()}
    )
    con.execute(
        f"create view ventes as select * from read_parquet('{(DOSSIER_DONNEES / 'ventes.parquet').as_posix()}')"
    )
    charger_communes(con)
    comptes = construire(con)
    con.execute(f"copy jeu to '{JEU.as_posix()}' (format parquet)")
    seuils = con.execute("select count(*) from medianes_reference").fetchone()
    print(json.dumps({"medianes_reference": seuils[0] if seuils else 0}))
    ecrire_rapport(con, comptes)


if __name__ == "__main__":
    main()
