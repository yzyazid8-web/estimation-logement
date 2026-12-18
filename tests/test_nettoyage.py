"""Nettoyage DVF sur de fausses ventes, inventées pour reproduire chaque piège du format."""

import csv
from itertools import pairwise
from pathlib import Path

import duckdb
import pytest

from estimation_logement.donnees.nettoyage import ETAPES, SCHEMA, nettoyer

# les 40 colonnes du vrai fichier ; celles qui ne sont pas renseignées restent vides
COLONNES = list(SCHEMA)


def ligne(mutation, type_local, surface="", pieces="", **autres):
    """Une ligne DVF fictive ; les valeurs par défaut décrivent une vente ordinaire."""
    valeurs = {
        "id_mutation": mutation,
        "date_mutation": "2021-06-15",
        "nature_mutation": "Vente",
        "valeur_fonciere": "200000",
        "code_commune": "01004",
        "code_departement": "01",
        "code_postal": "01500",
        "id_parcelle": f"P{mutation}",
        "lot1_numero": "",
        "nombre_lots": "0",
        "code_type_local": type_local,
        "surface_reelle_bati": surface,
        "nombre_pieces_principales": pieces,
        "code_nature_culture": "",
        "surface_terrain": "",
        "longitude": "5.3",
        "latitude": "45.9",
    }
    valeurs.update(autres)
    return valeurs


LIGNES = [
    # maison avec jardin et pré : deux lignes, mais un seul logement, terrain = 500 + 1 000
    # (l'adresse contient une virgule entre guillemets, comme dans le vrai fichier)
    ligne(
        "A",
        "1",
        "120",
        "5",
        code_nature_culture="J",
        surface_terrain="500",
        adresse_nom_voie="RUE ANNE, COMTE DE TOURVILLE",
    ),
    ligne("A", "1", "120", "5", code_nature_culture="P", surface_terrain="1000"),
    # appartement et sa cave : gardé, une dépendance
    # surface Carrez répartie sur deux lots ; celle de la cave ne doit pas etre ajoutée
    ligne(
        "B",
        "2",
        "45",
        "2",
        lot1_numero="12",
        nombre_lots="2",
        lot1_surface_carrez="30.5",
        lot2_surface_carrez="12.5",
    ),
    ligne("B", "3", "", "", lot1_numero="40", nombre_lots="2", lot1_surface_carrez="90"),
    # deux appartements pour un seul prix : retiré
    ligne("C", "2", "30", "1", lot1_numero="1"),
    ligne("C", "2", "50", "2", lot1_numero="2"),
    # échange, pas une vente : retiré
    ligne("D", "1", "90", "4", nature_mutation="Echange"),
    # maison et local commercial : retiré
    ligne("E", "1", "100", "4"),
    ligne("E", "4", "60", "0"),
    # surface impossible : retiré
    ligne("F", "2", "5", "1"),
    # coordonnées absentes : retiré
    ligne("G", "2", "40", "2", longitude="", latitude=""),
    # terrain nu, sans batiment : retiré à l'étape "exactement un logement", pas avant
    ligne("I", "", code_nature_culture="T", surface_terrain="800"),
    # Corse, vendue en 2022 : codes conservés en texte
    ligne(
        "H",
        "2",
        "55",
        "3",
        date_mutation="2022-03-01",
        code_commune="2A004",
        code_departement="2A",
        code_postal="20000",
    ),
]


@pytest.fixture
def resultat(tmp_path: Path) -> tuple[duckdb.DuckDBPyConnection, list[tuple]]:
    fichier = tmp_path / "dvf_test.csv"
    with fichier.open("w", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=COLONNES, restval="")
        ecrivain.writeheader()
        ecrivain.writerows(LIGNES)
    connexion = duckdb.connect()
    return connexion, nettoyer(connexion, [fichier])


@pytest.fixture
def con(resultat) -> duckdb.DuckDBPyConnection:
    return resultat[0]


def ventes(con: duckdb.DuckDBPyConnection) -> dict[str, dict]:
    resultat = con.execute("select * from ventes order by id_mutation")
    noms = [d[0] for d in resultat.description]
    return {r[0]: dict(zip(noms, r, strict=True)) for r in resultat.fetchall()}


def test_seules_les_ventes_valides_d_un_logement_restent(con) -> None:
    assert sorted(ventes(con)) == ["A", "B", "H"]


def test_maison_a_plusieurs_cultures_comptee_une_fois(con) -> None:
    maison = ventes(con)["A"]
    assert maison["type_local"] == "maison"
    assert maison["surface"] == 120
    assert maison["surface_terrain"] == 1500


def test_surface_carrez_du_logement_seul(con) -> None:
    assert ventes(con)["B"]["surface_carrez"] == 43  # 30,5 + 12,5, sans les 90 m2 de la cave
    assert ventes(con)["A"]["surface_carrez"] is None  # non déclarée : vide, et non zéro


def test_cave_comptee_comme_dependance(con) -> None:
    assert ventes(con)["B"]["nb_dependances"] == 1
    assert ventes(con)["A"]["nb_dependances"] == 0


def test_codes_geographiques_gardes_en_texte(con) -> None:
    assert ventes(con)["B"]["code_departement"] == "01"
    corse = ventes(con)["H"]
    assert (corse["code_departement"], corse["code_commune"]) == ("2A", "2A004")
    assert corse["annee"] == 2022


def test_comptes_par_etape_decroissants(resultat) -> None:
    comptes = resultat[1]
    totaux = [sum(n for i, _, _, n in comptes if i == etape) for etape in range(len(ETAPES))]
    assert totaux[0] == 9  # A à I
    assert totaux[-1] == 3  # A, B, H
    assert all(a >= b for a, b in pairwise(totaux))


def test_chaque_vente_retiree_a_la_bonne_etape(resultat) -> None:
    comptes = resultat[1]
    par_etape = {nom: sum(n for _, x, _, n in comptes if x == nom) for nom, _ in ETAPES}
    assert par_etape == {
        "toutes les mutations": 9,  # A à I
        "ventes": 8,  # sans l'échange D
        "prix renseigné et unique": 8,
        "sans local professionnel": 7,  # sans E ; le terrain nu I n'a aucun local et reste
        "exactement un logement": 5,  # sans C (deux appartements) ni I (terrain nu)
        "prix strictement positif": 5,
        "surface d'au moins 9 m2": 4,  # sans F
        "au moins une pièce": 4,
        "coordonnées présentes": 3,  # sans G
    }
