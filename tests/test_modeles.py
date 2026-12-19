"""Garde-fous contre les fuites de données, sur des ventes inventées."""

from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from estimation_logement.comparaison import bootstrap_apparie, preparer_x
from estimation_logement.mesures import mdape
from estimation_logement.modeles import (
    NUMERIQUES,
    Categories,
    cible,
    decouper_par_mise_a_jour,
    decouper_reglage,
    entrainer,
    predire,
    prix_estime,
    variables,
)
from estimation_logement.publication import derniere_vente_publiee


def ventes(n: int = 600, debut: date = date(2022, 7, 1), graine: int = 0) -> pd.DataFrame:
    """Fausses ventes d'apprentissage : le prix dépend de la surface et du prix local."""
    rng = np.random.default_rng(graine)
    surface = rng.uniform(20, 150, n)
    prix_m2_local = rng.uniform(1500, 6000, n)
    prix = surface * prix_m2_local * np.exp(rng.normal(0, 0.05, n))
    return pd.DataFrame(
        {
            "date_mutation": [debut + timedelta(days=int(j)) for j in rng.integers(0, 365, n)],
            "periode": "apprentissage",
            "prix": prix,
            "log_prix": np.log(prix),
            "type_local": rng.choice(["maison", "appartement"], n),
            "surface": surface,
            "pieces": rng.integers(1, 6, n),
            "surface_terrain": rng.integers(0, 2000, n),
            "nb_dependances": rng.integers(0, 3, n),
            "nombre_lots": rng.integers(0, 4, n),
            "surface_carrez": np.where(rng.random(n) < 0.5, surface * 0.98, np.nan),
            "code_departement": rng.choice(["01", "2A", "75"], n),
            "latitude": rng.uniform(43, 50, n),
            "longitude": rng.uniform(-1, 7, n),
            "prix_m2_local": prix_m2_local,
            "source_local": rng.choice(["commune", "departement"], n),
            "ventes_locales_commune": rng.integers(0, 100, n),
            "m2_parcelle": np.where(rng.random(n) < 0.5, prix_m2_local * 1.1, np.nan),
            "ventes_parcelle": rng.integers(0, 10, n),
            "m2_section": prix_m2_local * rng.uniform(0.8, 1.2, n),
            "ventes_section": rng.integers(0, 50, n),
            "m2_voisins": prix_m2_local * rng.uniform(0.8, 1.2, n),
            "rayon_voisins": rng.uniform(0, 5000, n),
            "niveau_vie_median": rng.uniform(15000, 35000, n),
            "logements": rng.integers(50, 100000, n),
            "part_vacants": rng.uniform(0, 0.2, n),
            "part_residences_secondaires": rng.uniform(0, 0.5, n),
            "part_maisons": rng.uniform(0, 1, n),
            "part_proprietaires": rng.uniform(0.2, 0.9, n),
            "part_avant_1946": rng.uniform(0, 0.6, n),
        }
    )


def test_reglage_pris_dans_l_apprentissage_seul() -> None:
    entr, regl = decouper_reglage(ventes())
    assert pd.to_datetime(entr.date_mutation).max() < pd.Timestamp("2022-10-01")
    assert pd.to_datetime(regl.date_mutation).min() >= pd.Timestamp("2022-10-01")
    # rien après décembre 2022 : pas encore publié quand la validation commence
    assert pd.to_datetime(regl.date_mutation).max() <= pd.Timestamp("2022-12-31")


def test_reglage_refuse_la_validation() -> None:
    df = ventes()
    df.loc[df.index[0], "periode"] = "validation"
    with pytest.raises(ValueError):
        decouper_reglage(df)
    df = ventes()
    df.loc[df.index[0], "date_mutation"] = date(2023, 8, 1)
    with pytest.raises(ValueError):
        decouper_reglage(df)


def test_reentrainement_sur_les_seules_ventes_publiees() -> None:
    apprentissage, validation = ventes(), ventes(debut=date(2023, 7, 1), graine=1)
    dates_v = pd.to_datetime(validation.date_mutation)
    vues = np.zeros(len(validation), dtype=int)
    for fin, publiees, lignes in decouper_par_mise_a_jour(apprentissage, validation):
        dernier_appris = pd.to_datetime(apprentissage.date_mutation[publiees]).max()
        # la vente apprise la plus récente était publiée à la date de la plus ancienne vente estimée
        assert dernier_appris <= fin
        assert fin <= pd.Timestamp(derniere_vente_publiee(dates_v[lignes].min().date()))
        vues += lignes
    assert (vues == 1).all()  # chaque vente est estimée une fois, par un seul modèle


def test_variables_calculees_ligne_par_ligne() -> None:
    # une vente donne les memes variables, seule ou au milieu des autres : rien ne passe d'une vente
    # à l'autre (pas de moyenne, de rang ou de normalisation calculés sur le lot)
    df = ventes()
    seule = variables(df.iloc[[5]])
    pd.testing.assert_frame_equal(seule, variables(df).iloc[[5]])


def test_surface_carrez_incoherente_ou_absente_ignoree() -> None:
    df = ventes(4)
    df["surface"] = 50.0
    # normale, absente, virgule oubliée, trop petite
    df["surface_carrez"] = [45.0, np.nan, 4500.0, 5.0]
    ecart = variables(df).ecart_carrez
    assert ecart.iloc[0] == pytest.approx(np.log(0.9))
    assert ecart.iloc[1:].isna().all()


def test_categories_apprises_sur_l_entrainement() -> None:
    entr, autre = ventes(), ventes(graine=1)
    autre.loc[autre.index[0], "code_departement"] = "974"  # inconnu à l'entrainement
    categories = Categories().apprendre(variables(entr))
    x = categories.appliquer(variables(autre))
    assert pd.isna(x.code_departement.iloc[0])
    assert "974" not in list(x.code_departement.cat.categories)


def test_mise_a_l_echelle_apprise_sur_l_entrainement() -> None:
    entr, autre = ventes(), ventes(graine=1)
    autre["surface"] *= 10  # une autre distribution ne doit pas changer la mise à l'échelle
    modele, _ = entrainer("lineaire", {"alpha": 1.0}, variables(entr), cible(entr, "prix"))
    predire("lineaire", modele, variables(autre))
    echelle = modele.named_steps["transformation"].named_transformers_["num"]["echelle"]
    np.testing.assert_allclose(echelle.mean_, variables(entr)[NUMERIQUES].mean().to_numpy())


def test_valeurs_manquantes_remplacees_par_la_mediane_de_l_entrainement() -> None:
    entr, autre = ventes(), ventes(graine=1)
    entr.loc[entr.index[:50], "niveau_vie_median"] = np.nan  # secret statistique
    autre["niveau_vie_median"] = np.nan
    modele, _ = entrainer("lineaire", {"alpha": 1.0}, variables(entr), cible(entr, "prix"))
    assert np.isfinite(predire("lineaire", modele, variables(autre))).all()
    mediane = modele.named_steps["transformation"].named_transformers_["num"]["mediane"]
    i = NUMERIQUES.index("log_niveau_vie_median")
    assert mediane.statistics_[i] == pytest.approx(variables(entr).log_niveau_vie_median.median())


@pytest.mark.parametrize("option", ["prix", "ecart"])
def test_cible_et_prix_estime_se_correspondent(option: str) -> None:
    df = ventes()
    np.testing.assert_allclose(prix_estime(df, cible(df, option), option), df.prix)


def test_controle_cible_melangee_detecte_un_vrai_signal() -> None:
    # sur des données où le prix dépend des variables, le modèle entrainé sur les prix mélangés doit
    # etre nettement moins bon : sinon le controle ne prouverait rien
    entr, test = ventes(2000), ventes(500, graine=1)
    categories = Categories().apprendre(variables(entr))
    x_e, x_t = preparer_x("lightgbm", entr, categories), preparer_x("lightgbm", test, categories)
    y = cible(entr, "prix")
    params = {"num_leaves": 15, "learning_rate": 0.1}
    vrai, _ = entrainer("lightgbm", params, x_e, y, n_arbres=200)
    faux, _ = entrainer(
        "lightgbm", params, x_e, np.random.default_rng(0).permutation(y), n_arbres=200
    )
    erreur_vraie = mdape(test.prix, prix_estime(test, predire("lightgbm", vrai, x_t), "prix"))
    erreur_melangee = mdape(test.prix, prix_estime(test, predire("lightgbm", faux, x_t), "prix"))
    assert erreur_vraie < 0.15 < erreur_melangee


def test_bootstrap_nul_pour_deux_estimations_identiques() -> None:
    prix = np.array([100.0, 200.0, 300.0, 400.0])
    estime = np.array([110.0, 190.0, 330.0, 380.0])
    assert bootstrap_apparie(prix, estime, estime, tirages=50) == (0.0, 0.0, 0.0)


@pytest.mark.parametrize("nom", ["lineaire", "xgboost", "lightgbm", "catboost"])
def test_chaque_modele_s_entraine_avec_arret_anticipe(nom: str) -> None:
    entr, regl = ventes(400), ventes(200, debut=date(2023, 4, 1), graine=1)
    categories = Categories().apprendre(variables(entr))
    x_e, x_r = preparer_x(nom, entr, categories), preparer_x(nom, regl, categories)
    params = {
        "lineaire": {"alpha": 1.0},
        "xgboost": {"max_depth": 3, "learning_rate": 0.1},
        "lightgbm": {"num_leaves": 15, "learning_rate": 0.1},
        "catboost": {"depth": 4, "learning_rate": 0.1},
    }[nom]
    modele, arbres = entrainer(nom, params, x_e, cible(entr, "ecart"), x_r, cible(regl, "ecart"))
    assert predire(nom, modele, x_r).shape == (len(regl),)
    assert arbres is None if nom == "lineaire" else 1 <= arbres <= 2000
