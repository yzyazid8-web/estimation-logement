"""Rapport agrégé de la comparaison des modèles (publiable : aucune vente, seulement des mesures)."""

from typing import Any

import numpy as np
import pandas as pd

from estimation_logement.comparaison import DOSSIER_MODELES, RAPPORT, bootstrap_apparie
from estimation_logement.mesures import resume
from estimation_logement.reference import nombre

SIMPLICITE = ["lineaire", "lightgbm", "xgboost", "catboost"]  # du plus simple au plus lourd
NOMS = {
    "lineaire": "Régression linéaire (Ridge)",
    "xgboost": "XGBoost",
    "lightgbm": "LightGBM",
    "catboost": "CatBoost",
}
CIBLES = {"prix": "prix", "ecart": "écart à la référence"}


def points(x: float) -> str:
    """Écart entre deux pourcentages, en points."""
    return f"{100 * x:+.1f}".replace(".", ",") + " pts"


def pourcent(x: float, signe: bool = False) -> str:
    texte = f"{100 * x:+.1f}" if signe else f"{100 * x:.1f}"
    return texte.replace(".", ",") + " %"


def choisir(
    resultats: dict[str, Any], validation: pd.DataFrame
) -> tuple[dict[str, Any], list[str]]:
    prix = validation.prix.to_numpy()
    lignes = resultats["modeles"]
    meilleur = min(lignes, key=lambda r: r["validation"]["mdape"])
    estime = {
        (r["modele"], r["option"]): np.load(
            DOSSIER_MODELES / f"validation_{r['modele']}_{r['option']}.npy"
        )
        for r in lignes
    }
    notes = []
    retenu = meilleur
    for r in sorted(lignes, key=lambda r: SIMPLICITE.index(r["modele"])):
        if SIMPLICITE.index(r["modele"]) >= SIMPLICITE.index(meilleur["modele"]):
            break
        ecart, bas, haut = bootstrap_apparie(
            prix,
            estime[(r["modele"], r["option"])],
            estime[(meilleur["modele"], meilleur["option"])],
        )
        notes.append(
            f"{NOMS[r['modele']]} ({CIBLES[r['option']]}) contre le meilleur : {points(ecart)} "
            f"[{points(bas)} ; {points(haut)}]"
        )
        if bas <= 0 <= haut:
            retenu = r
            break
    return retenu, notes


def par_mois(validation: pd.DataFrame, estime: np.ndarray, reference: np.ndarray) -> list[str]:
    """Tableau mensuel : montre si l'erreur et le biais se dégradent quand le marché bouge."""
    mois = pd.to_datetime(validation.date_mutation).dt.strftime("%Y-%m").to_numpy()
    prix = validation.prix.to_numpy()
    lignes = [
        "| Mois | Ventes | MdAPE | Biais | MdAPE de la référence | Biais de la référence |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for m in sorted(set(mois)):
        ici = mois == m
        modele, ref = resume(prix[ici], estime[ici]), resume(prix[ici], reference[ici])
        lignes.append(
            f"| {m} | {nombre(int(ici.sum()))} | {pourcent(modele['mdape'])} | "
            f"{pourcent(modele['biais'], True)} | {pourcent(ref['mdape'])} | "
            f"{pourcent(ref['biais'], True)} |"
        )
    return lignes


def ecrire_rapport(
    resultats: dict[str, Any], validation: pd.DataFrame, reference: np.ndarray
) -> None:
    v = resultats["ventes"]
    budget = resultats["budget"]
    ref = resultats["reference"]
    melange = resultats["controle_cible_melangee"]
    lignes = [
        "# Comparaison des modèles",
        "",
        "Réglage des hyperparamètres avec Optuna, meme budget pour chaque modèle "
        f"({budget['essais']} essais ou {budget['duree_max_s'] // 60} minutes, au premier atteint) : "
        f"entrainement sur un échantillon fixe de {nombre(v['entrainement_reglage'])} ventes de juillet à septembre 2022, "
        f"mesure et arret anticipé sur {nombre(v['reglage'])} ventes d'octobre à décembre 2022.",
        "",
        "Le modèle ne voit que les ventes déjà publiées. DVF est mis à jour en avril (ventes jusqu'à fin décembre) et "
        "en octobre (ventes jusqu'à fin juin), et une mise à jour compte à partir du mois suivant. Le meilleur réglage "
        f"est donc réentrainé à chaque mise à jour, puis mesuré sur la validation ({nombre(v['validation'])} ventes du "
        "second semestre 2023). Le test reste verrouillé.",
        "",
        "| Ventes estimées | Dernière vente connue | Ventes apprises |",
        "|---:|---|---:|",
        *[
            f"| {nombre(e['ventes_estimees'])} | {e['derniere_vente']} | {nombre(e['ventes_apprises'])} |"
            for e in resultats["modeles"][0]["entrainements"]
        ],
        "",
        "Deux cibles : le **prix** (son logarithme), ou l'**écart à la référence** (prix local récent × surface), "
        "le niveau des prix venant alors du prix local récent. Les prix locaux sont actualisés avec l'indice "
        "Notaires-INSEE.",
        "",
        "## Résultats sur la validation",
        "",
        "| Modèle | Cible | MdAPE | PE10 | PE20 | Biais | Écart de MdAPE à la référence [IC 95 %] | Essais |",
        "|---|---|---:|---:|---:|---:|---|---:|",
        f"| Référence métier | | {pourcent(ref['mdape'])} | {pourcent(ref['pe10'])} | {pourcent(ref['pe20'])} | "
        f"{pourcent(ref['biais'], True)} | | |",
    ]
    for r in sorted(resultats["modeles"], key=lambda r: r["validation"]["mdape"]):
        m = r["validation"]
        ecart, bas, haut = r["ecart_mdape_vs_reference"]
        lignes.append(
            f"| {NOMS[r['modele']]} | {CIBLES[r['option']]} | {pourcent(m['mdape'])} | {pourcent(m['pe10'])} | "
            f"{pourcent(m['pe20'])} | {pourcent(m['biais'], True)} | {points(ecart)} "
            f"[{points(bas)} ; {points(haut)}] | {r['essais']} |"
        )
    retenu, notes = choisir(resultats, validation)
    estime_retenu = np.load(
        DOSSIER_MODELES / f"validation_{retenu['modele']}_{retenu['option']}.npy"
    )
    lignes += [
        "",
        "## Modèle retenu",
        "",
        f"**{NOMS[retenu['modele']]}, cible : {CIBLES[retenu['option']]}** "
        f"(MdAPE de {pourcent(retenu['validation']['mdape'])} sur la validation).",
        "",
        "Règle fixée avant les résultats : le meilleur MdAPE ; si un modèle plus simple n'en est pas "
        "significativement éloigné (intervalle à 95 % qui contient 0), le plus simple.",
        "",
        *[f"- {n}" for n in notes],
        "",
        "## Erreur et biais par mois",
        "",
        "Modèle retenu et référence métier, mois par mois sur la validation.",
        "",
        *par_mois(validation, estime_retenu, reference),
        "",
        "## Controle de fuite : cible mélangée",
        "",
        "LightGBM entrainé une fois sur les vrais prix, une fois sur les prix mélangés au hasard, et mesuré "
        "sur la période de réglage. Avec les prix mélangés, aucune variable ne doit permettre de retrouver le prix.",
        "",
        f"- vrais prix : MdAPE de {pourcent(melange['mdape_cible_vraie'])} ;",
        f"- prix mélangés : MdAPE de {pourcent(melange['mdape_cible_melangee'])}.",
    ]
    RAPPORT.parent.mkdir(parents=True, exist_ok=True)
    RAPPORT.write_text("\n".join(lignes) + "\n", encoding="utf-8")
