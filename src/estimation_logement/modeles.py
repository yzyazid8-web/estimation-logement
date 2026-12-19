"""Modèles d'estimation : régression linéaire et modèles à arbres."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any

import duckdb
import numpy as np
import pandas as pd

from estimation_logement.preparation import DEBUT_REGLAGE, DEBUT_VALIDATION, JEU
from estimation_logement.publication import derniere_vente_publiee, dernieres_ventes_publiees

NUMERIQUES = [
    "log_surface",
    "pieces",
    "log_terrain",
    "nb_dependances",
    "nombre_lots",
    "ecart_carrez",
    "latitude",
    "longitude",
    "log_prix_m2_local",
    "log_ventes_locales",
    # immeuble et quartier : écart au prix local, et nombre de ventes sur lequel il repose
    "ecart_parcelle",
    "log_ventes_parcelle",
    "ecart_section",
    "log_ventes_section",
    # ventes voisines : écart au prix local, et rayon dans lequel elles se trouvent
    "ecart_voisins",
    "log_rayon_voisins",
    # commune (INSEE, éditions publiées avant la période étudiée)
    "log_niveau_vie_median",
    "log_logements",
    "part_vacants",
    "part_residences_secondaires",
    "part_maisons",
    "part_proprietaires",
    "part_avant_1946",
]
CATEGORIELLES = ["type_local", "code_departement", "source_local"]
COLONNES_LUES = [
    "date_mutation", "periode", "prix", "log_prix", "type_local", "surface", "pieces",
    "surface_terrain", "nb_dependances", "nombre_lots", "code_departement", "latitude",
    "surface_carrez",
    "longitude", "prix_m2_local", "source_local", "ventes_locales_commune",
    "m2_parcelle", "ventes_parcelle", "m2_section", "ventes_section",
    "m2_voisins", "rayon_voisins",
    "niveau_vie_median", "logements", "part_vacants", "part_residences_secondaires",
    "part_maisons", "part_proprietaires", "part_avant_1946",
]  # fmt: skip
OPTIONS = ("prix", "ecart")  # cible : le prix, ou l'écart à la référence (prix local x surface)
GRAINE = 0
# au-delà d'un rapport de 3 entre les deux surfaces : erreur de saisie, valeur ignorée
RAPPORT_MAX_CARREZ = 3


def charger_apprentissage_et_validation(
    chemin: str = JEU.as_posix(),
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Les deux seules périodes utilisées ici ; le test reste verrouillé."""
    con = duckdb.connect()
    # seulement les colonnes utiles
    colonnes = ", ".join(COLONNES_LUES)
    jeu = con.execute(
        f"select {colonnes} from read_parquet('{chemin}') "
        "where periode in ('apprentissage', 'validation')"
    ).df()
    return jeu[jeu.periode == "apprentissage"].copy(), jeu[jeu.periode == "validation"].copy()


def decouper_reglage(apprentissage: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Entrainement (juillet à septembre 2022) et réglage (octobre à décembre 2022).

    Les ventes de janvier à juin 2023 sont écartées : elles n'étaient pas encore publiées au début de
    la validation.
    """
    if (apprentissage.periode != "apprentissage").any():
        raise ValueError("le réglage ne doit utiliser que la période d'apprentissage")
    dates = pd.to_datetime(apprentissage.date_mutation)
    if (dates >= pd.Timestamp(DEBUT_VALIDATION)).any():
        raise ValueError("une vente de la validation ou du test est entrée dans le réglage")
    entrainement = dates < pd.Timestamp(DEBUT_REGLAGE)
    publiees = dates <= pd.Timestamp(derniere_vente_publiee(DEBUT_VALIDATION))
    return apprentissage[entrainement].copy(), apprentissage[~entrainement & publiees].copy()


def decouper_par_mise_a_jour(
    apprentissage: pd.DataFrame, a_estimer: pd.DataFrame
) -> Iterator[tuple[pd.Timestamp, np.ndarray, np.ndarray]]:
    """Réentrainement à chaque mise à jour de DVF, comme en production.

    Pour chaque mise à jour : la dernière vente publiée, les lignes de l'apprentissage déjà publiées,
    et les lignes à estimer pendant que cette mise à jour est la plus récente.
    """
    dates = pd.to_datetime(apprentissage.date_mutation)
    connue = dernieres_ventes_publiees(a_estimer.date_mutation)
    for fin in sorted(connue.unique()):
        yield fin, (dates <= fin).to_numpy(), (connue == fin).to_numpy()


def ecart_carrez(df: pd.DataFrame) -> pd.Series:
    """Surface Carrez (mesurée) rapportée à la surface fiscale ; vide si absente ou incohérente."""
    ecart = np.log(df.surface_carrez / df.surface)
    return ecart.where(ecart.abs() <= np.log(RAPPORT_MAX_CARREZ))


def variables(df: pd.DataFrame) -> pd.DataFrame:
    """Variables calculées ligne par ligne : aucune information ne passe d'une vente à l'autre."""
    return pd.DataFrame(
        {
            "log_surface": np.log(df.surface),
            "pieces": df.pieces,
            "log_terrain": np.log1p(df.surface_terrain),
            "nb_dependances": df.nb_dependances,
            "nombre_lots": df.nombre_lots,
            "ecart_carrez": ecart_carrez(df),
            "latitude": df.latitude,
            "longitude": df.longitude,
            "log_prix_m2_local": np.log(df.prix_m2_local),
            "log_ventes_locales": np.log1p(df.ventes_locales_commune),
            "ecart_parcelle": np.log(df.m2_parcelle / df.prix_m2_local),
            "log_ventes_parcelle": np.log1p(df.ventes_parcelle),
            "ecart_section": np.log(df.m2_section / df.prix_m2_local),
            "log_ventes_section": np.log1p(df.ventes_section),
            "ecart_voisins": np.log(df.m2_voisins / df.prix_m2_local),
            "log_rayon_voisins": np.log1p(df.rayon_voisins),
            "log_niveau_vie_median": np.log(df.niveau_vie_median),
            "log_logements": np.log1p(df.logements),
            "part_vacants": df.part_vacants,
            "part_residences_secondaires": df.part_residences_secondaires,
            "part_maisons": df.part_maisons,
            "part_proprietaires": df.part_proprietaires,
            "part_avant_1946": df.part_avant_1946,
            "type_local": df.type_local.astype(str),
            "code_departement": df.code_departement.astype(str),
            "source_local": df.source_local.astype(str),
        },
        index=df.index,
    )


def log_reference(df: pd.DataFrame) -> np.ndarray:
    """Logarithme du prix de référence : prix local récent au m2 × surface."""
    return np.log(df.prix_m2_local.to_numpy() * df.surface.to_numpy())


def cible(df: pd.DataFrame, option: str) -> np.ndarray:
    if option == "prix":
        return df.log_prix.to_numpy()
    if option == "ecart":
        return df.log_prix.to_numpy() - log_reference(df)
    raise ValueError(f"option inconnue : {option}")


def prix_estime(df: pd.DataFrame, prediction: np.ndarray, option: str) -> np.ndarray:
    if option == "prix":
        return np.exp(prediction)
    return np.exp(prediction + log_reference(df))


@dataclass
class Categories:
    """Catégories apprises sur l'entrainement ; une catégorie inconnue devient une valeur manquante."""

    valeurs: dict[str, list[str]] = field(default_factory=dict)

    def apprendre(self, x: pd.DataFrame) -> "Categories":
        self.valeurs = {c: sorted(x[c].unique()) for c in CATEGORIELLES}
        return self

    def appliquer(self, x: pd.DataFrame) -> pd.DataFrame:
        x = x.copy()
        for c, valeurs in self.valeurs.items():
            connue = x[c].where(x[c].isin(valeurs))  # inconnue : valeur manquante
            x[c] = pd.Categorical(connue, categories=valeurs)
        return x


# modèles : chacun reçoit des hyperparamètres et renvoie un objet avec fit / predict


def modele_lineaire(params: dict[str, Any]) -> Any:
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler

    transformation = ColumnTransformer(
        [
            # valeur manquante remplacée par la médiane de l'entrainement, puis mise à l'échelle
            (
                "num",
                Pipeline(
                    [("mediane", SimpleImputer(strategy="median")), ("echelle", StandardScaler())]
                ),
                NUMERIQUES,
            ),
            ("cat", OneHotEncoder(handle_unknown="ignore"), CATEGORIELLES),
        ]
    )
    return Pipeline([("transformation", transformation), ("ridge", Ridge(alpha=params["alpha"]))])


def espace_lineaire(essai: Any) -> dict[str, Any]:
    return {"alpha": essai.suggest_float("alpha", 1e-3, 1e3, log=True)}


# espaces inspirés de Grinsztajn et al. (NeurIPS 2022), resserrés pour tenir sur CPU
def espace_xgboost(essai: Any) -> dict[str, Any]:
    return {
        "max_depth": essai.suggest_int("max_depth", 3, 11),
        "learning_rate": essai.suggest_float("learning_rate", 1e-2, 0.3, log=True),
        "subsample": essai.suggest_float("subsample", 0.5, 1.0),
        "colsample_bytree": essai.suggest_float("colsample_bytree", 0.5, 1.0),
        "min_child_weight": essai.suggest_float("min_child_weight", 1, 100, log=True),
        "reg_alpha": essai.suggest_float("reg_alpha", 1e-8, 1e2, log=True),
        "reg_lambda": essai.suggest_float("reg_lambda", 1, 4, log=True),
        "gamma": essai.suggest_float("gamma", 1e-8, 1, log=True),
    }


def espace_lightgbm(essai: Any) -> dict[str, Any]:
    return {
        "num_leaves": essai.suggest_int("num_leaves", 16, 512, log=True),
        "learning_rate": essai.suggest_float("learning_rate", 1e-2, 0.3, log=True),
        "min_child_samples": essai.suggest_int("min_child_samples", 5, 200, log=True),
        "subsample": essai.suggest_float("subsample", 0.5, 1.0),
        "subsample_freq": 1,
        "colsample_bytree": essai.suggest_float("colsample_bytree", 0.5, 1.0),
        "reg_alpha": essai.suggest_float("reg_alpha", 1e-8, 1e2, log=True),
        "reg_lambda": essai.suggest_float("reg_lambda", 1e-8, 1e2, log=True),
    }


def espace_catboost(essai: Any) -> dict[str, Any]:
    return {
        "depth": essai.suggest_int("depth", 4, 10),
        "learning_rate": essai.suggest_float("learning_rate", 1e-2, 0.3, log=True),
        "l2_leaf_reg": essai.suggest_float("l2_leaf_reg", 1, 10, log=True),
        "bagging_temperature": essai.suggest_float("bagging_temperature", 0, 1),
        "random_strength": essai.suggest_float("random_strength", 1e-3, 10, log=True),
    }


ARBRES_MAX = 2000
ARRET_ANTICIPE = 50


def entrainer(
    nom: str,
    params: dict[str, Any],
    x: pd.DataFrame,
    y: np.ndarray,
    x_arret: pd.DataFrame | None = None,
    y_arret: np.ndarray | None = None,
    n_arbres: int | None = None,
) -> tuple[Any, int | None]:
    """Entraine un modèle, avec des données d'arret, renvoie aussi le meilleur nombre d'arbres. """
    arbres = n_arbres or ARBRES_MAX
    if nom == "lineaire":
        return modele_lineaire(params).fit(x, y), None
    if nom == "xgboost":
        from xgboost import XGBRegressor

        modele = XGBRegressor(
            n_estimators=arbres,
            tree_method="hist",
            enable_categorical=True,
            max_cat_to_onehot=1,
            early_stopping_rounds=ARRET_ANTICIPE if x_arret is not None else None,
            random_state=GRAINE,
            n_jobs=-1,
            **params,
        )
        jeux = [(x_arret, y_arret)] if x_arret is not None else None
        modele.fit(x, y, eval_set=jeux, verbose=False)
        meilleur = modele.best_iteration + 1 if x_arret is not None else None
        return modele, meilleur
    if nom == "lightgbm":
        import lightgbm as lgb

        modele = lgb.LGBMRegressor(
            n_estimators=arbres, random_state=GRAINE, n_jobs=-1, verbose=-1, **params
        )
        if x_arret is not None and y_arret is not None:
            modele.fit(
                x,
                y,
                eval_X=(x_arret,),
                eval_y=(y_arret,),
                callbacks=[lgb.early_stopping(ARRET_ANTICIPE, verbose=False)],
            )
            return modele, modele.best_iteration_
        return modele.fit(x, y), None
    if nom == "catboost":
        from catboost import CatBoostRegressor

        arret_cb = {"od_type": "Iter", "od_wait": ARRET_ANTICIPE} if x_arret is not None else {}
        modele = CatBoostRegressor(
            iterations=arbres,
            cat_features=CATEGORIELLES,
            random_seed=GRAINE,
            verbose=False,
            thread_count=-1,
            allow_writing_files=False,
            used_ram_limit="3gb",  # CatBoost est le plus gourmand en mémoire
            **arret_cb,
            **params,
        )
        # CatBoost veut des catégories en texte
        x_texte = x.astype({c: str for c in CATEGORIELLES})
        if x_arret is not None:
            arret = x_arret.astype({c: str for c in CATEGORIELLES})
            modele.fit(x_texte, y, eval_set=(arret, y_arret), use_best_model=True)
            return modele, modele.get_best_iteration() + 1
        return modele.fit(x_texte, y), None
    raise ValueError(f"modèle inconnu : {nom}")


def predire(nom: str, modele: Any, x: pd.DataFrame) -> np.ndarray:
    if nom == "catboost":
        x = x.astype({c: str for c in CATEGORIELLES})
    return np.asarray(modele.predict(x), dtype=float)


ESPACES: dict[str, Callable[[Any], dict[str, Any]]] = {
    "lineaire": espace_lineaire,
    "xgboost": espace_xgboost,
    "lightgbm": espace_lightgbm,
    "catboost": espace_catboost,
}
