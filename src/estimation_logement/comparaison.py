"""Réglage, entrainement final et comparaison des modèles sur la validation.

Pour chaque cible (prix, ou écart à la référence) et chaque modèle :
1. réglage des hyperparamètres avec Optuna, meme budget pour tous : entrainement sur un échantillon
   fixe d'octobre 2021 à mars 2022, mesure et arret anticipé sur avril à juin 2022 ;
2. réentrainement du meilleur réglage sur tout l'apprentissage ;
3. une seule mesure sur la validation (second semestre 2022), avec intervalles par bootstrap apparié.

Le test n'est jamais lu. Les modèles restent dans `models/`, jamais versionné.
"""

import gc
import json
import time
from typing import Any

import joblib
import numpy as np
import optuna
import pandas as pd

from estimation_logement import DOSSIER_DONNEES, RACINE
from estimation_logement.mesures import mdape, resume
from estimation_logement.modeles import (
    ESPACES,
    GRAINE,
    OPTIONS,
    Categories,
    charger_apprentissage_et_validation,
    cible,
    decouper_reglage,
    entrainer,
    log_reference,
    predire,
    prix_estime,
    variables,
)

ECHANTILLON_REGLAGE = 200_000
ESSAIS = 40
DUREE_MAX_S = (
    20 * 60
)  # meme budget pour chaque modèle : 40 essais ou 20 minutes, au premier atteint
TIRAGES_BOOTSTRAP = 300
DOSSIER_MODELES = RACINE / "models"
RESULTATS = DOSSIER_DONNEES / "resultats_modeles.json"
RAPPORT = RACINE / "reports" / "modeles.md"


def preparer_x(nom: str, df: pd.DataFrame, categories: Categories) -> pd.DataFrame:
    x = variables(df)
    return categories.appliquer(x) if nom in ("xgboost", "lightgbm") else x


def regler(
    nom: str, option: str, entr: pd.DataFrame, regl: pd.DataFrame
) -> tuple[dict[str, Any], int | None, int]:
    categories = Categories().apprendre(variables(entr))
    x_e, y_e = preparer_x(nom, entr, categories), cible(entr, option)
    x_r, y_r = preparer_x(nom, regl, categories), cible(regl, option)
    prix_r = regl.prix.to_numpy()

    def objectif(essai: optuna.Trial) -> float:
        params = ESPACES[nom](essai)
        modele, meilleur = entrainer(nom, params, x_e, y_e, x_r, y_r)
        essai.set_user_attr("arbres", meilleur)
        return mdape(prix_r, prix_estime(regl, predire(nom, modele, x_r), option))

    etude = optuna.create_study(
        direction="minimize", sampler=optuna.samplers.TPESampler(seed=GRAINE)
    )
    etude.optimize(objectif, n_trials=ESSAIS, timeout=DUREE_MAX_S)
    meilleur = etude.best_trial
    return meilleur.params, meilleur.user_attrs.get("arbres"), len(etude.trials)


def bootstrap_apparie(
    prix: np.ndarray, estime_a: np.ndarray, estime_b: np.ndarray, tirages: int = TIRAGES_BOOTSTRAP
) -> tuple[float, float, float]:
    """Écart de MdAPE (a moins b) sur les memes ventes, avec intervalle de confiance à 95 %."""
    rng = np.random.default_rng(GRAINE)
    erreur_a = np.abs(estime_a - prix) / prix
    erreur_b = np.abs(estime_b - prix) / prix
    ecarts = []
    for _ in range(tirages):
        i = rng.integers(0, len(prix), len(prix))
        ecarts.append(np.median(erreur_a[i]) - np.median(erreur_b[i]))
    bas, haut = np.percentile(ecarts, [2.5, 97.5])
    return float(np.median(erreur_a) - np.median(erreur_b)), float(bas), float(haut)


def controle_cible_melangee(entr: pd.DataFrame, regl: pd.DataFrame) -> dict[str, float]:
    """Si l'on mélange les prix de l'entrainement, le modèle doit devenir mauvais. S'il reste bon, une
    variable contient la réponse. Mesuré sur le réglage, jamais sur la validation."""
    categories = Categories().apprendre(variables(entr))
    x_e, x_r = preparer_x("lightgbm", entr, categories), preparer_x("lightgbm", regl, categories)
    y = cible(entr, "prix")
    melange = np.random.default_rng(GRAINE).permutation(y)
    params = {"num_leaves": 63, "learning_rate": 0.05}
    vrai, _ = entrainer("lightgbm", params, x_e, y, n_arbres=300)
    faux, _ = entrainer("lightgbm", params, x_e, melange, n_arbres=300)
    prix = regl.prix.to_numpy()
    return {
        "mdape_cible_vraie": mdape(prix, prix_estime(regl, predire("lightgbm", vrai, x_r), "prix")),
        "mdape_cible_melangee": mdape(
            prix, prix_estime(regl, predire("lightgbm", faux, x_r), "prix")
        ),
    }


def main() -> None:
    import mlflow

    # suivi local des expériences, jamais versionné 
    mlflow.set_tracking_uri(f"sqlite:///{(RACINE / 'mlflow.db').as_posix()}")
    mlflow.set_experiment("estimation-logement")
    DOSSIER_MODELES.mkdir(exist_ok=True)

    apprentissage, validation = charger_apprentissage_et_validation()
    entr, regl = decouper_reglage(apprentissage)
    echantillon = entr.sample(min(ECHANTILLON_REGLAGE, len(entr)), random_state=GRAINE)
    prix_v = validation.prix.to_numpy()
    reference_v = np.exp(log_reference(validation))
    # reprise : si un calcul avec le meme budget a été interrompu, on garde les modèles terminés
    budget = {"essais": ESSAIS, "duree_max_s": DUREE_MAX_S, "echantillon": ECHANTILLON_REGLAGE}
    precedent = json.loads(RESULTATS.read_text(encoding="utf-8")) if RESULTATS.exists() else {}
    if precedent.get("budget") == budget:
        resultats: dict[str, Any] = precedent
        print(f"reprise : {len(resultats['modeles'])} modèles déjà terminés", flush=True)
    else:
        resultats = {
            "budget": budget,
            "ventes": {
                "entrainement_reglage": len(echantillon),
                "reglage": len(regl),
                "apprentissage": len(apprentissage),
                "validation": len(validation),
            },
            "reference": resume(prix_v, reference_v),
            "controle_cible_melangee": controle_cible_melangee(echantillon, regl),
            "modeles": [],
        }
        print(json.dumps(resultats["controle_cible_melangee"]), flush=True)
    faits = {(r["modele"], r["option"]) for r in resultats["modeles"]}

    for option in OPTIONS:
        for nom in ESPACES:
            if (nom, option) in faits:
                continue
            debut = time.perf_counter()
            params, arbres, essais = regler(nom, option, echantillon, regl)
            duree_reglage = time.perf_counter() - debut
            # réentrainement sur tout l'apprentissage, catégories apprises sur l'apprentissage
            categories = Categories().apprendre(variables(apprentissage))
            x_a = preparer_x(nom, apprentissage, categories)
            debut = time.perf_counter()
            modele, _ = entrainer(nom, params, x_a, cible(apprentissage, option), n_arbres=arbres)
            duree_final = time.perf_counter() - debut
            estime_v = prix_estime(
                validation, predire(nom, modele, preparer_x(nom, validation, categories)), option
            )
            joblib.dump(modele, DOSSIER_MODELES / f"{nom}_{option}.joblib")
            mesures_v = resume(prix_v, estime_v)
            ligne = {
                "modele": nom,
                "option": option,
                "essais": essais,
                "arbres": arbres,
                "params": params,
                "duree_reglage_s": round(duree_reglage),
                "duree_entrainement_s": round(duree_final),
                "validation": mesures_v,
                "ecart_mdape_vs_reference": bootstrap_apparie(prix_v, estime_v, reference_v),
            }
            resultats["modeles"].append(ligne)
            np.save(DOSSIER_MODELES / f"validation_{nom}_{option}.npy", estime_v)
            with mlflow.start_run(run_name=f"{nom}_{option}"):
                mlflow.log_params({**params, "option": option, "modele": nom, "arbres": arbres})
                mlflow.log_metrics({f"validation_{k}": v for k, v in mesures_v.items()})
            print(
                json.dumps({k: ligne[k] for k in ("modele", "option", "essais", "validation")}),
                flush=True,
            )
            RESULTATS.write_text(json.dumps(resultats, indent=2), encoding="utf-8")
            del modele, x_a
            gc.collect()

    from estimation_logement.rapport_modeles import ecrire_rapport

    ecrire_rapport(resultats, validation, reference_v)


if __name__ == "__main__":
    main()
