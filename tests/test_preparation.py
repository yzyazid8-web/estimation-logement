"""Préparation du jeu, sur de fausses ventes inventées."""

import math
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pytest

from estimation_logement import preparation
from estimation_logement.preparation import charger, construire, noter_ouverture_test

COLONNES = (
    "id_mutation varchar, date_mutation date, annee integer, prix double, type_local varchar, "
    "surface integer, pieces integer, surface_terrain integer, nb_dependances integer, "
    "nombre_lots integer, code_commune varchar, code_departement varchar, latitude double, "
    "longitude double"
)


def vente(
    ident, jour, prix_m2, commune="01001", departement="01", type_local="appartement", terrain=0
):
    """Une fausse vente de 50 m2 au prix au m2 donné."""
    return (
        ident, jour, jour.year, prix_m2 * 50, type_local, 50, 2, terrain, 0, 1,
        commune, departement, 45.0, 5.0,
    )  # fmt: skip


def jeu(ventes: list[tuple]) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    con.execute(f"create table ventes ({COLONNES})")
    con.executemany(f"insert into ventes values ({', '.join(['?'] * 14)})", ventes)
    construire(con)
    return con


def ligne(con: duckdb.DuckDBPyConnection, jour: date, commune_prix: float) -> tuple:
    return con.execute(
        "select prix_m2_local, source_local, periode from jeu where date_mutation = ? and prix = ?",
        [jour, commune_prix * 50],
    ).fetchone()


# douze ventes à 2 000 €/m2 dans la commune, de septembre 2021 à février 2022 (historique)
HISTOIRE = [vente(f"h{i}", date(2021, 9, 1) + timedelta(days=15 * i), 2000) for i in range(12)]
CIBLE = date(2022, 9, 15)  # sa fenetre : du 15/03/2021 au 15/03/2022, ventes publiées seulement


def test_prix_local_publie_avec_six_mois_de_retard() -> None:
    # 13 ventes à 3 000 €/m2 dans chacune des trois zones interdites : les 6 derniers mois (pas encore
    # publiées), le jour meme, et après. Chaque série suffit à déplacer la médiane des 12 ventes
    # publiées à 2 000 €/m2 si elle était comptée à tort.
    recentes = [vente(f"r{i}", date(2022, 4, 1) + timedelta(days=i), 3000) for i in range(13)]
    meme_jour = [vente(f"j{i}", CIBLE, 3000) for i in range(13)]
    apres = [vente(f"p{i}", CIBLE + timedelta(days=1 + i), 3000) for i in range(13)]
    con = jeu(HISTOIRE + [vente("cible", CIBLE, 2100)] + recentes + meme_jour + apres)
    assert ligne(con, CIBLE, 2100) == (2000, "commune", "apprentissage")


def test_fenetre_limitee_a_dix_huit_mois() -> None:
    # plus de 18 mois après la dernière vente de l'historique : plus aucune vente dans la fenetre
    jour = HISTOIRE[-1][1] + timedelta(days=549)
    reference = vente("ref", CIBLE, 2000, commune="01999")  # fixe la médiane d'apprentissage
    con = jeu(HISTOIRE + [reference, vente("tard", jour, 2100)])
    assert ligne(con, jour, 2100)[:2] == (None, None)


def test_departement_quand_la_commune_a_trop_peu_de_ventes() -> None:
    con = jeu(HISTOIRE + [vente("ailleurs", CIBLE, 2100, commune="01999")])
    assert ligne(con, CIBLE, 2100)[:2] == (2000, "departement")


def test_bornes_des_periodes_et_historique_exclu() -> None:
    jours = {
        date(2022, 6, 30): None,  # historique : absent du jeu
        date(2022, 7, 1): "apprentissage",
        date(2023, 6, 30): "apprentissage",
        date(2023, 7, 1): "validation",
        date(2023, 12, 31): "validation",
        date(2024, 1, 1): "test",
    }
    con = jeu([vente(str(j), j, 2000) for j in jours] + HISTOIRE)
    for jour, attendu in jours.items():
        trouve = con.execute("select periode from jeu where date_mutation = ?", [jour]).fetchone()
        assert (trouve[0] if trouve else None) == attendu, jour


def test_historique_complet_des_la_premiere_vente_de_l_apprentissage() -> None:
    # la première vente de l'apprentissage doit voir les ventes du tout premier jour de l'historique
    debut = preparation.DEBUT_APPRENTISSAGE
    anciennes = [vente(f"a{i}", preparation.DEBUT_HISTORIQUE, 2000) for i in range(10)]
    con = jeu(anciennes + [vente("premiere", debut, 2100)])
    assert ligne(con, debut, 2100) == (2000, "commune", "apprentissage")


def tendance(con: duckdb.DuckDBPyConnection, jour: date, prix_m2: float) -> float | None:
    trouve = con.execute(
        "select tendance_departement from jeu where date_mutation = ? and prix = ?",
        [jour, prix_m2 * 50],
    ).fetchone()
    return trouve[0] if trouve else None


def test_tendance_du_departement_sur_les_ventes_publiees() -> None:
    # 12 ventes à 2 000 €/m2 de 18 à 12 mois avant la vente, 12 à 2 200 €/m2 de 12 à 6 mois avant :
    # le marché a monté de 10 %. Dans d'autres communes du département, pour vérifier le niveau.
    anciennes = [vente(f"a{i}", date(2021, 4, 1) + timedelta(days=10 * i), 2000, commune=f"01{i:03}")
                 for i in range(12)]  # fmt: skip
    recentes = [vente(f"r{i}", date(2021, 10, 1) + timedelta(days=10 * i), 2200, commune=f"01{i:03}")
                for i in range(12)]  # fmt: skip
    # 13 ventes à 9 000 €/m2 dans chaque zone interdite : pas encore publiées, le jour meme, après
    interdites = [vente(f"n{i}", date(2022, 4, 1) + timedelta(days=i), 9000) for i in range(13)]
    interdites += [vente(f"j{i}", CIBLE, 9000) for i in range(13)]
    interdites += [vente(f"p{i}", CIBLE + timedelta(days=1 + i), 9000) for i in range(13)]
    con = jeu(anciennes + recentes + interdites + [vente("cible", CIBLE, 2100)])
    assert tendance(con, CIBLE, 2100) == pytest.approx(math.log(2200 / 2000))


def test_pas_de_jour_commun_aux_deux_fenetres_de_la_tendance() -> None:
    # une vente pile 12 mois avant appartient à la fenetre récente seulement
    anciennes = [vente(f"a{i}", date(2021, 4, 1), 2000) for i in range(10)]
    pile = [vente(f"m{i}", date(2021, 9, 15), 2200) for i in range(10)]
    con = jeu(anciennes + pile + [vente("cible", CIBLE, 2100)])
    assert tendance(con, CIBLE, 2100) == pytest.approx(math.log(2200 / 2000))


def test_pas_de_tendance_avec_trop_peu_de_ventes() -> None:
    anciennes = [vente(f"a{i}", date(2021, 4, 1), 2000) for i in range(9)]
    recentes = [vente(f"r{i}", date(2021, 10, 1), 2200) for i in range(12)]
    con = jeu(anciennes + recentes + [vente("cible", CIBLE, 2100)])
    assert tendance(con, CIBLE, 2100) is None


def test_maisons_de_plus_d_un_hectare_hors_perimetre() -> None:
    jour = CIBLE
    maisons = [vente(f"m{i}", jour, 2000, type_local="maison") for i in range(3)]
    con = jeu(
        maisons
        + [
            vente("ferme", jour, 1990, type_local="maison", terrain=20_000),
            vente("jardin", jour, 1995, type_local="maison", terrain=800),
        ]
    )
    prix = {p for (p,) in con.execute("select prix / 50 from jeu").fetchall()}
    assert 1995 in prix and 1990 not in prix


def test_seuils_calcules_sur_l_apprentissage_seulement() -> None:
    apprentissage = [vente(f"a{i}", CIBLE, 2000) for i in range(5)]
    test = [
        vente("t_normal", date(2024, 3, 1), 9000),  # 4,5 fois la médiane d'apprentissage : gardée
        vente("t_aberrant", date(2024, 3, 1), 11000),  # 5,5 fois : retirée
    ]
    # ces ventes très chères du test ne doivent pas déplacer la médiane de référence
    test += [vente(f"t{i}", date(2024, 4, 1), 9500) for i in range(20)]
    con = jeu(apprentissage + test)
    prix_m2 = {
        p for (p,) in con.execute("select prix / 50 from jeu where periode = 'test'").fetchall()
    }
    assert 9000 in prix_m2 and 11000 not in prix_m2


def test_test_verrouille() -> None:
    with pytest.raises(PermissionError):
        charger("test")
    with pytest.raises(PermissionError):
        charger("test", ouvrir_test=True)  # un motif est obligatoire


def test_journal_des_ouvertures(tmp_path: Path) -> None:
    journal = tmp_path / "journal_test.md"
    noter_ouverture_test("évaluation finale du modèle retenu", journal)
    noter_ouverture_test("intervalles conformes", journal)
    contenu = journal.read_text(encoding="utf-8")
    assert contenu.count("\n- ") == 2 and "évaluation finale" in contenu


def test_constantes_coherentes() -> None:
    assert (
        preparation.DEBUT_HISTORIQUE
        < preparation.DEBUT_APPRENTISSAGE
        < preparation.DEBUT_REGLAGE
        < preparation.DEBUT_VALIDATION
        < preparation.DEBUT_TEST
    )
