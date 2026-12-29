"""Jeu de données pour l'estimation : périmètre, ventes de marché, prix local récent, périodes."""

import json
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb
import pandas as pd

from estimation_logement import DOSSIER_DONNEES, RACINE
from estimation_logement.donnees.indice import FICHIER as FICHIER_INDICE
from estimation_logement.donnees.indice import coefficients, lire
from estimation_logement.publication import dernieres_ventes_publiees
from estimation_logement.voisins import prix_voisins

# périodes, bornes de début incluses
# l'historique commence un an avant la dernière vente publiée au début de l'apprentissage
DEBUT_HISTORIQUE = date(2021, 1, 1)  # sert seulement d'historique aux variables de marché
DEBUT_APPRENTISSAGE = date(2022, 7, 1)
# réglage des hyperparamètres : d'octobre à décembre 2022, les derniers mois déjà publiés quand la
# validation commence
DEBUT_REGLAGE = date(2022, 10, 1)
DEBUT_VALIDATION = date(2023, 7, 1)
DEBUT_TEST = date(2024, 1, 1)

# périmètre et ventes de marché
TERRAIN_MAX_MAISON_M2 = 10_000  # au-delà : exploitations agricoles, hors périmètre "logement"
ECART_MAX_MEDIANE = 5  # prix au m2 gardé entre médiane / 5 et médiane x 5 (département, type)

# variables de marché : les 12 derniers mois déjà publiés à la date de la vente (voir publication.py)
FENETRE_MOIS = 12
MIN_VENTES_LOCALES = 10
# identifiant de parcelle : commune (5 caractères), préfixe (3), section (2), numéro (4)
LONGUEUR_SECTION = 10
VOISINS = 20  # nombre de ventes voisines
ILE_DE_FRANCE = ("75", "77", "78", "91", "92", "93", "94", "95")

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
    con: duckdb.DuckDBPyConnection, ventes: str = "ventes", indice: pd.DataFrame | None = None
) -> list[tuple[str, str, int]]:
    """Construit la table `jeu` à partir de la table ou vue `ventes` ; renvoie (étape, période, n).

    Les variables INSEE viennent de la table `communes` si elle existe (sinon elles restent vides).
    `indice` actualise les prix locaux au dernier trimestre connu ; sans lui, ils restent tels quels.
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

    # dernière vente publiée à la date de chaque vente : une seule règle pour toutes les variables
    jours = con.execute("select distinct date_mutation from etape_marche").df()
    jours["derniere_publiee"] = dernieres_ventes_publiees(jours.date_mutation)
    con.register("jours", jours)
    con.execute(
        "create or replace table calendrier as "
        "select date_mutation::date as date_mutation, derniere_publiee::date as derniere_publiee "
        "from jours"
    )
    con.execute(
        "create or replace table etape_cibles as "
        "select * from etape_marche join calendrier using (date_mutation) "
        "where periode <> 'historique'"
    )
    # prix local récent, du plus large au plus proche : la parcelle est l'immeuble d'un appartement,
    # la section cadastrale un quartier ; memes ventes publiées, meme fenetre
    prix_par_zone(con, "departement", "code_departement")
    prix_par_zone(con, "commune", "code_commune")
    prix_par_zone(con, "section", f"left(id_parcelle, {LONGUEUR_SECTION})")
    prix_par_zone(con, "parcelle", "id_parcelle")
    con.execute(
        f"""
        create or replace table etape_local as
        select e.*,
            co.m2 as m2_commune, coalesce(co.n, 0) as n_commune,
            de.m2 as m2_departement, coalesce(de.n, 0) as n_departement,
            pa.m2 as m2_parcelle, coalesce(pa.n, 0) as ventes_parcelle,
            se.m2 as m2_section, coalesce(se.n, 0) as ventes_section
        from etape_cibles e
        left join zone_commune co on co.zone = e.code_commune
            and co.type_local = e.type_local and co.derniere_publiee = e.derniere_publiee
        left join zone_departement de on de.zone = e.code_departement
            and de.type_local = e.type_local and de.derniere_publiee = e.derniere_publiee
        left join zone_parcelle pa on pa.zone = e.id_parcelle
            and pa.type_local = e.type_local and pa.derniere_publiee = e.derniere_publiee
        left join zone_section se on se.zone = left(e.id_parcelle, {LONGUEUR_SECTION})
            and se.type_local = e.type_local and se.derniere_publiee = e.derniere_publiee
        """
    )
    # actualisation des prix locaux : ils datent de plusieurs mois, l'indice des prix est plus récent
    coef = pd.DataFrame(
        {"date_mutation": [], "idf": [], "type_local": [], "coefficient": []}
    ).astype({"date_mutation": "datetime64[ns]", "idf": bool, "type_local": str})
    if indice is not None:
        jours_cibles = con.execute("select distinct date_mutation from etape_cibles").df()
        coef = coefficients(indice, jours_cibles.date_mutation)
    con.register("coefficients", coef)
    sans_indice = "1" if indice is None else "null"
    # ventes les plus proches, sans s'arreter aux limites de la commune ou de la section
    # ordre fixe : dans un immeuble, plus de VOISINS ventes peuvent etre à la meme distance, et le choix
    # entre elles dépendrait sinon de l'ordre des lignes, donc de l'exécution
    ventes_marche = con.execute(
        "select id_mutation, date_mutation, type_local, latitude, longitude, prix_m2 "
        "from etape_marche order by date_mutation, id_mutation"
    ).df()
    proches = prix_voisins(ventes_marche, VOISINS, FENETRE_MOIS, pd.Timestamp(DEBUT_APPRENTISSAGE))
    con.register("voisins", proches)
    idf = ", ".join(f"'{d}'" for d in ILE_DE_FRANCE)
    con.execute(
        f"""
        create or replace table jeu as
        select
            date_mutation, annee, periode, prix, ln(prix) as log_prix,
            type_local, surface, pieces, surface_terrain, nb_dependances, nombre_lots,
            surface_carrez,
            code_departement, latitude, longitude,
            k * case when n_commune >= {MIN_VENTES_LOCALES} then m2_commune
                 when n_departement >= {MIN_VENTES_LOCALES} then m2_departement end as prix_m2_local,
            case when n_commune >= {MIN_VENTES_LOCALES} then 'commune'
                 when n_departement >= {MIN_VENTES_LOCALES} then 'departement' end as source_local,
            n_commune as ventes_locales_commune,
            -- l'identifiant de la parcelle n'entre jamais dans le jeu, seulement ces agrégats
            k * m2_parcelle as m2_parcelle, ventes_parcelle,
            k * m2_section as m2_section, ventes_section,
            k * m2_voisins as m2_voisins, rayon_voisins,
            {", ".join(f"c.{x}" for x in COLONNES_COMMUNES)}
        from (
            select e.*, coalesce(i.coefficient, {sans_indice}) as k
            from etape_local e
            left join coefficients i on i.date_mutation::date = e.date_mutation
                and i.type_local = e.type_local
                and i.idf = (e.code_departement in ({idf}))
        )
        left join communes c using (code_commune)
        left join voisins using (id_mutation)
        """
    )
    comptes += compter(con, "sans l'historique (janvier 2021 à juin 2022)", "jeu")
    return comptes


def prix_par_zone(con: duckdb.DuckDBPyConnection, nom: str, zone: str) -> None:
    """Table `zone_<nom>` : prix médian et nombre de ventes par zone et type de bien, sur les 12
    derniers mois publiés, pour chaque mise à jour de DVF. `zone` est l'expression SQL de la zone."""
    con.execute(
        f"""
        create or replace table zone_{nom} as
        select d.derniere_publiee, {zone} as zone, v.type_local,
            median(v.prix_m2) as m2, count(*) as n
        from (select distinct derniere_publiee from etape_cibles) d
        join etape_marche v
            on v.date_mutation > d.derniere_publiee - interval {FENETRE_MOIS} months
            and v.date_mutation <= d.derniere_publiee
        group by all
        """
    )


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
    comptes = construire(con, indice=lire(FICHIER_INDICE.read_bytes()))
    con.execute(f"copy jeu to '{JEU.as_posix()}' (format parquet)")
    seuils = con.execute("select count(*) from medianes_reference").fetchone()
    print(json.dumps({"medianes_reference": seuils[0] if seuils else 0}))
    ecrire_rapport(con, comptes)


if __name__ == "__main__":
    main()
