"""Réglage, entrainement final et comparaison des modèles sur la validation."""

import gc
import hashlib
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
    CATEGORIELLES,
    ESPACES,
    GRAINE,
    NUMERIQUES,
    OPTIONS,
    Categories,
    charger_apprentissage_et_validation,
    cible,
    decouper_par_mise_a_jour,
    decouper_reglage,
    entrainer,
    log_reference,
    predire,
    prix_estime,
    variables,
)
from estimation_logement.preparation import DEBUT_APPRENTISSAGE, DEBUT_REGLAGE, DEBUT_TEST, JEU
from estimation_logement.publication import MOIS_APRES_AVRIL, MOIS_APRES_OCTOBRE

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


def estimer_par_mise_a_jour(
    nom: str,
    option: str,
    params: dict[str, Any],
    arbres: int | None,
    apprentissage: pd.DataFrame,
    a_estimer: pd.DataFrame,
) -> tuple[np.ndarray, list[dict[str, Any]]]:
    """Réentraine à chaque mise à jour de DVF et n'estime que les ventes conclues ensuite."""
    estime = np.full(len(a_estimer), np.nan)
    entrainements = []
    for fin, publiees, lignes in decouper_par_mise_a_jour(apprentissage, a_estimer):
        connues, ventes = apprentissage[publiees], a_estimer[lignes]
        # catégories apprises sur les seules ventes publiées
        categories = Categories().apprendre(variables(connues))
        x = preparer_x(nom, connues, categories)
        modele, _ = entrainer(nom, params, x, cible(connues, option), n_arbres=arbres)
        estime[lignes] = prix_estime(
            ventes, predire(nom, modele, preparer_x(nom, ventes, categories)), option
        )
        joblib.dump(modele, DOSSIER_MODELES / f"{nom}_{option}_{fin:%Y-%m}.joblib")
        entrainements.append(
            {
                "derniere_vente": f"{fin:%Y-%m-%d}",
                "ventes_apprises": len(connues),
                "ventes_estimees": len(ventes),
            }
        )
        del modele, x, connues, ventes
        gc.collect()
    return estime, entrainements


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
    # reprise : si un calcul avec le meme budget, le meme calendrier et les memes variables a été
    # interrompu, on garde les modèles terminés ; sinon tout est recalculé
    budget = {
        "essais": ESSAIS,
        "duree_max_s": DUREE_MAX_S,
        "echantillon": ECHANTILLON_REGLAGE,
        "calendrier": [str(DEBUT_APPRENTISSAGE), str(DEBUT_REGLAGE), str(DEBUT_TEST)],
        "publication": [MOIS_APRES_AVRIL, MOIS_APRES_OCTOBRE],
        "variables": NUMERIQUES + CATEGORIELLES,
        # si le jeu a été reconstruit, les anciens modèles ne sont plus valables
        "jeu": hashlib.sha256(JEU.read_bytes()).hexdigest(),
    }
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
            debut = time.perf_counter()
            estime_v, entrainements = estimer_par_mise_a_jour(
                nom, option, params, arbres, apprentissage, validation
            )
            duree_final = time.perf_counter() - debut
            mesures_v = resume(prix_v, estime_v)
            ligne = {
                "modele": nom,
                "option": option,
                "essais": essais,
                "arbres": arbres,
                "params": params,
                "duree_reglage_s": round(duree_reglage),
                "duree_entrainement_s": round(duree_final),
                "entrainements": entrainements,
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

    from estimation_logement.rapport_modeles import ecrire_rapport

    ecrire_rapport(resultats, validation, reference_v)


if __name__ == "__main__":
    main()
