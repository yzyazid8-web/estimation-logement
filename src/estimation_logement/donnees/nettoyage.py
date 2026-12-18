"""Nettoyage des ventes DVF en SQL (DuckDB) : une ligne par vente d'un seul logement."""

from collections.abc import Sequence
from pathlib import Path

import duckdb

# codes de `code_type_local`
MAISON, APPARTEMENT, DEPENDANCE = 1, 2, 3
SURFACE_MIN_M2 = 9

# surface Carrez d'un logement : somme de ses lots (5 au plus dans le fichier)
CARREZ = " + ".join(f"coalesce(lot{i}_surface_carrez, 0)" for i in range(1, 6))

TEXTE, ENTIER, REEL = "VARCHAR", "BIGINT", "DOUBLE"
SCHEMA: dict[str, str] = {
    "id_mutation": TEXTE,
    "date_mutation": "DATE",
    "numero_disposition": TEXTE,
    "nature_mutation": TEXTE,
    "valeur_fonciere": REEL,
    "adresse_numero": TEXTE,
    "adresse_suffixe": TEXTE,
    "adresse_nom_voie": TEXTE,
    "adresse_code_voie": TEXTE,
    "code_postal": TEXTE,
    "code_commune": TEXTE,
    "nom_commune": TEXTE,
    "code_departement": TEXTE,
    "ancien_code_commune": TEXTE,
    "ancien_nom_commune": TEXTE,
    "id_parcelle": TEXTE,
    "ancien_id_parcelle": TEXTE,
    "numero_volume": TEXTE,
    **{f"lot{i}_numero": TEXTE for i in range(1, 6)},
    **{f"lot{i}_surface_carrez": REEL for i in range(1, 6)},
    "nombre_lots": ENTIER,
    "code_type_local": ENTIER,
    "type_local": TEXTE,
    "surface_reelle_bati": ENTIER,
    "nombre_pieces_principales": ENTIER,
    "code_nature_culture": TEXTE,
    "nature_culture": TEXTE,
    "code_nature_culture_speciale": TEXTE,
    "nature_culture_speciale": TEXTE,
    "surface_terrain": ENTIER,
    "longitude": REEL,
    "latitude": REEL,
}


def lire_lignes(con: duckdb.DuckDBPyConnection, fichiers: Sequence[Path]) -> None:
    """Crée la vue `lignes` sur les fichiers DVF bruts, avec le schéma déclaré."""
    liste = ", ".join(f"'{Path(f).as_posix()}'" for f in fichiers)
    types = ", ".join(f"'{c}': '{t}'" for c, t in SCHEMA.items())
    con.execute(
        f"create or replace view lignes as select * from read_csv([{liste}], header = true, "
        f"delim = ',', quote = '\"', escape = '\"', union_by_name = true, types = {{{types}}})"
    )


MUTATIONS = f"""
create or replace table mutations as
with par_mutation as (
    select
        id_mutation,
        any_value(nature_mutation) as nature_mutation,
        any_value(date_mutation) as date_mutation,
        -- 0 si le prix est absent, plus de 1 si les lignes portent des prix différents
        count(distinct valeur_fonciere) as nb_prix,
        any_value(valeur_fonciere) as prix,
        -- un logement distinct = une parcelle, un type, une surface, un nombre de pièces, un lot
        count(distinct case when code_type_local in ({MAISON}, {APPARTEMENT})
            then concat_ws('|', id_parcelle, code_type_local, surface_reelle_bati,
                           nombre_pieces_principales, lot1_numero) end) as nb_logements,
        count(distinct case when code_type_local = {DEPENDANCE}
            then concat_ws('|', id_parcelle, lot1_numero, surface_reelle_bati) end) as nb_dependances,
        -- coalesce : une vente de terrain nu n'a aucun local, donc aucun local professionnel
        coalesce(bool_or(code_type_local > {DEPENDANCE}), false) as local_professionnel
    from lignes
    group by id_mutation
)
select * from par_mutation
"""

# attributs du logement unique, et surface de terrain sans double compte des cultures
LOGEMENTS = f"""
create or replace table logements as
with logement as (
    select
        id_mutation,
        any_value(code_type_local) as code_type_local,
        any_value(surface_reelle_bati) as surface,
        any_value(nombre_pieces_principales) as pieces,
        any_value(nombre_lots) as nombre_lots,
        nullif(max({CARREZ}), 0) as surface_carrez,  -- vide si elle n'est pas déclarée
        any_value(id_parcelle) as id_parcelle,
        any_value(code_commune) as code_commune,
        any_value(code_departement) as code_departement,
        any_value(longitude) as longitude,
        any_value(latitude) as latitude
    from lignes
    where code_type_local in ({MAISON}, {APPARTEMENT})
    group by id_mutation
),
terrain as (
    select id_mutation, sum(surface_terrain) as surface_terrain
    from (
        select distinct id_mutation, id_parcelle, code_nature_culture, surface_terrain
        from lignes
        where surface_terrain is not null
    )
    group by id_mutation
)
select l.*, coalesce(t.surface_terrain, 0) as surface_terrain
from logement l left join terrain t using (id_mutation)
"""

# règles appliquées dans l'ordre ; chaque étape est comptée par année dans le rapport de qualité
ETAPES: list[tuple[str, str]] = [
    ("toutes les mutations", "true"),
    ("ventes", "m.nature_mutation = 'Vente'"),
    ("prix renseigné et unique", "m.nb_prix = 1"),
    ("sans local professionnel", "not m.local_professionnel"),
    ("exactement un logement", "m.nb_logements = 1"),
    ("prix strictement positif", "m.prix > 0"),
    (f"surface d'au moins {SURFACE_MIN_M2} m2", f"l.surface >= {SURFACE_MIN_M2}"),
    ("au moins une pièce", "l.pieces >= 1"),
    ("coordonnées présentes", "l.latitude is not null and l.longitude is not null"),
]


def condition_jusqua(etape: int) -> str:
    return " and ".join(f"({c})" for _, c in ETAPES[: etape + 1])


def nettoyer(con: duckdb.DuckDBPyConnection, fichiers: Sequence[Path]) -> list[tuple]:
    """Construit la table `ventes` ; renvoie les comptes (étape, année, nombre) du rapport."""
    lire_lignes(con, fichiers)
    con.execute(MUTATIONS)
    con.execute(LOGEMENTS)
    base = "from mutations m left join logements l using (id_mutation)"
    comptes = []
    for i, (nom, _) in enumerate(ETAPES):
        lignes = con.execute(
            f"select year(m.date_mutation) as annee, count(*) {base} "
            f"where {condition_jusqua(i)} group by annee order by annee"
        ).fetchall()
        comptes += [(i, nom, annee, n) for annee, n in lignes]
    con.execute(
        f"""
        create or replace table ventes as
        select
            m.id_mutation,
            m.date_mutation,
            year(m.date_mutation) as annee,
            m.prix,
            case l.code_type_local when {MAISON} then 'maison' else 'appartement' end as type_local,
            l.surface, l.pieces, l.surface_terrain, m.nb_dependances, l.nombre_lots,
            l.surface_carrez,
            l.id_parcelle, l.code_commune, l.code_departement, l.latitude, l.longitude
        {base}
        where {condition_jusqua(len(ETAPES) - 1)}
        """
    )
    return comptes
