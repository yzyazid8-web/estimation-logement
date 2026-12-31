"""Fourchette de prix par prédiction conforme, calibrée sur des ventes publiées mais non apprises."""

import json
import math
from typing import Any

import joblib
import numpy as np
import pandas as pd

from estimation_logement import DOSSIER_DONNEES, RACINE
from estimation_logement.comparaison import DOSSIER_MODELES, RESULTATS, preparer_x
from estimation_logement.modeles import (
    GRAINE,
    Categories,
    charger_apprentissage_et_validation,
    cible,
    decouper_par_mise_a_jour,
    entrainer,
    predire,
    prix_estime,
    variables,
)
from estimation_logement.preparation import ILE_DE_FRANCE
from estimation_logement.reference import nombre

NIVEAUX = (0.8, 0.9)
MOIS_CALIBRATION = 3  # les derniers mois publiés servent à calibrer, le reste à entrainer
MIN_VENTES_GROUPE = 1000  # en dessous, le groupe prend les bornes de l'ensemble
METHODES = {
    "globale": "Conforme, ensemble",
    "groupe": "Conforme, par groupe",
    "difficulte": "Conforme, selon la difficulté",
}
# modèle de difficulté : erreur médiane attendue (en log) pour chaque vente
PARAMS_DIFFICULTE = {
    "objective": "quantile",
    "alpha": 0.5,
    "num_leaves": 63,
    "learning_rate": 0.05,
    "min_child_samples": 200,
}
ARBRES_DIFFICULTE = 300
DIFFICULTE_MIN = 0.01  # évite une fourchette nulle
CLASSES_DIFFICULTE = 5
RESULTATS_INTERVALLES = DOSSIER_DONNEES / "resultats_intervalles.json"
RAPPORT = RACINE / "reports" / "intervalles.md"


def quantile_conforme(scores: np.ndarray, niveau: float) -> float:
    """Quantile corrigé pour n fini : le score d'une nouvelle vente le dépasse avec proba <= 1 - niveau."""
    n = len(scores)
    k = math.ceil((n + 1) * niveau)
    if k > n:
        return math.inf
    return float(np.partition(scores, k - 1)[k - 1])


def bornes(residus: np.ndarray, niveau: float) -> tuple[float, float]:
    """Bornes en log autour de l'estimation ; chaque coté exclut au plus (1 - niveau) / 2."""
    cote = 1 - (1 - niveau) / 2
    return -quantile_conforme(-residus, cote), quantile_conforme(residus, cote)


def bornes_par_groupe(
    residus: np.ndarray, groupes: np.ndarray, niveau: float
) -> dict[str, tuple[float, float]]:
    """Bornes calculées séparément par groupe ; "ensemble" sert aux groupes trop petits."""
    table = {"ensemble": bornes(residus, niveau)}
    for g in np.unique(groupes):
        ici = groupes == g
        if ici.sum() >= MIN_VENTES_GROUPE:
            table[str(g)] = bornes(residus[ici], niveau)
    return table


def appliquer(
    estime: np.ndarray,
    groupes: np.ndarray,
    table: dict[str, tuple[float, float]],
    echelle: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Bornes en log, multipliées par la difficulté de chaque vente si elle est donnée."""
    e = np.ones(len(estime)) if echelle is None else echelle
    bas = np.array([table.get(str(g), table["ensemble"])[0] for g in groupes])
    haut = np.array([table.get(str(g), table["ensemble"])[1] for g in groupes])
    return estime * np.exp(bas * e), estime * np.exp(haut * e)


def partager(n: int) -> np.ndarray:
    """Moitié de la calibration qui apprend la difficulté ; l'autre moitié calibre."""
    return np.random.default_rng(GRAINE).permutation(n) < n // 2


def apprendre_difficulte(calib: pd.DataFrame, residus: np.ndarray, categories: Categories) -> Any:
    x = preparer_x("lightgbm", calib, categories)
    modele, _ = entrainer(
        "lightgbm", PARAMS_DIFFICULTE, x, np.abs(residus), n_arbres=ARBRES_DIFFICULTE
    )
    return modele


def difficulte(modele: Any, df: pd.DataFrame, categories: Categories) -> np.ndarray:
    prevue = predire("lightgbm", modele, preparer_x("lightgbm", df, categories))
    return np.maximum(prevue, DIFFICULTE_MIN)


def groupes(df: pd.DataFrame) -> np.ndarray:
    zone = np.where(df.code_departement.isin(ILE_DE_FRANCE), "Ile-de-France", "hors Ile-de-France")
    return (df.type_local.astype(str) + ", " + zone).to_numpy()


def mesurer(prix: np.ndarray, estime: np.ndarray, bas: np.ndarray, haut: np.ndarray) -> dict:
    return {
        "ventes": len(prix),
        "couverture": float(np.mean((prix >= bas) & (prix <= haut))),
        "largeur": float(np.median((haut - bas) / estime)),
        "largeur_q1": float(np.quantile((haut - bas) / estime, 0.25)),
        "largeur_q3": float(np.quantile((haut - bas) / estime, 0.75)),
        "sous_la_fourchette": float(np.mean(prix < bas)),
        "au_dessus": float(np.mean(prix > haut)),
    }


def retenu() -> dict[str, Any]:
    from estimation_logement.rapport_modeles import choisir

    resultats = json.loads(RESULTATS.read_text(encoding="utf-8"))
    _, validation = charger_apprentissage_et_validation()
    modele, _ = choisir(resultats, validation)
    return modele


def calibrer(
    nom: str,
    option: str,
    params: dict[str, Any],
    arbres: int | None,
    connues: pd.DataFrame,
    fin: pd.Timestamp,
) -> tuple[np.ndarray, pd.DataFrame, dict[str, Any]]:
    """Modèle entrainé sans les derniers mois publiés, résidus (log) sur ces mois."""
    dates = pd.to_datetime(connues.date_mutation)
    debut = fin + pd.Timedelta(days=1) - pd.DateOffset(months=MOIS_CALIBRATION)
    entr, calib = connues[dates < debut], connues[dates >= debut]
    categories = Categories().apprendre(variables(entr))
    modele, _ = entrainer(
        nom, params, preparer_x(nom, entr, categories), cible(entr, option), n_arbres=arbres
    )
    estime = prix_estime(calib, predire(nom, modele, preparer_x(nom, calib, categories)), option)
    infos = {
        "derniere_vente": f"{fin:%Y-%m-%d}",
        "entrainement": len(entr),
        "calibration": len(calib),
        "debut_calibration": f"{debut:%Y-%m-%d}",
    }
    return np.log(calib.prix.to_numpy()) - np.log(estime), calib, infos


def main() -> None:
    choix = retenu()
    nom, option, params, arbres = choix["modele"], choix["option"], choix["params"], choix["arbres"]
    apprentissage, validation = charger_apprentissage_et_validation()
    prix = validation.prix.to_numpy()
    estime = np.full(len(validation), np.nan)
    bas = {(m, n): np.full(len(validation), np.nan) for m in METHODES for n in NIVEAUX}
    haut = {k: v.copy() for k, v in bas.items()}
    echelle_v = np.full(len(validation), np.nan)
    calibrations = []

    for fin, publiees, lignes in decouper_par_mise_a_jour(apprentissage, validation):
        connues, ventes = apprentissage[publiees], validation[lignes]
        residus, calib, infos = calibrer(nom, option, params, arbres, connues, fin)
        g_calib = groupes(calib)
        calibrations.append(infos)
        # difficulté apprise sur une moitié, scores normalisés calibrés sur l'autre
        cat_calib = Categories().apprendre(variables(calib))
        a = partager(len(calib))
        modele_d = apprendre_difficulte(calib[a], residus[a], cat_calib)
        normalises = residus[~a] / difficulte(modele_d, calib[~a], cat_calib)
        echelle_v[lignes] = difficulte(modele_d, ventes, cat_calib)
        # modèle déployé, déjà entrainé par la comparaison
        modele = joblib.load(DOSSIER_MODELES / f"{nom}_{option}_{fin:%Y-%m}.joblib")
        categories = Categories().apprendre(variables(connues))
        x = preparer_x(nom, ventes, categories)
        estime[lignes] = prix_estime(ventes, predire(nom, modele, x), option)
        g_ventes = groupes(ventes)
        for n in NIVEAUX:
            tables = {
                "globale": {"ensemble": bornes(residus, n)},
                "groupe": bornes_par_groupe(residus, g_calib, n),
            }
            tables["difficulte"] = {"ensemble": bornes(normalises, n)}
            for m, table in tables.items():
                echelle = echelle_v[lignes] if m == "difficulte" else None
                bas[(m, n)][lignes], haut[(m, n)][lignes] = appliquer(
                    estime[lignes], g_ventes, table, echelle
                )
                infos[f"bornes_{m}_{round(100 * n)}"] = table

    # controle : meme estimation que celle mesurée par la comparaison
    attendu = np.load(DOSSIER_MODELES / f"validation_{nom}_{option}.npy")
    if not np.allclose(estime, attendu, rtol=1e-6):
        raise RuntimeError("les estimations ne correspondent pas à celles de la comparaison")

    mois = pd.to_datetime(validation.date_mutation).dt.strftime("%Y-%m").to_numpy()
    g_val = groupes(validation)
    # classes de difficulté prévue, de la plus facile (1) à la plus difficile
    rang = pd.qcut(echelle_v, CLASSES_DIFFICULTE, labels=False)
    classe = np.array([f"{r + 1} sur {CLASSES_DIFFICULTE}" for r in rang])
    mesures: dict[str, Any] = {}
    for (m, n), b in bas.items():
        h = haut[(m, n)]
        cle = f"{m}_{round(100 * n)}"
        mesures[cle] = {
            "ensemble": mesurer(prix, estime, b, h),
            "mois": {
                k: mesurer(prix[mois == k], estime[mois == k], b[mois == k], h[mois == k])
                for k in sorted(set(mois))
            },
            "groupes": {
                k: mesurer(prix[g_val == k], estime[g_val == k], b[g_val == k], h[g_val == k])
                for k in sorted(set(g_val))
            },
            "difficulte": {
                k: mesurer(prix[classe == k], estime[classe == k], b[classe == k], h[classe == k])
                for k in sorted(set(classe))
            },
        }
    resultats = {
        "modele": nom,
        "option": option,
        "calibrations": calibrations,
        "mesures": mesures,
    }
    RESULTATS_INTERVALLES.write_text(json.dumps(resultats, indent=2), encoding="utf-8")
    ecrire_rapport(resultats)


def pourcent(x: float) -> str:
    return f"{100 * x:.1f}".replace(".", ",") + " %"


def ecrire_rapport(resultats: dict[str, Any]) -> None:
    from estimation_logement.rapport_modeles import CIBLES, NOMS

    mesures = resultats["mesures"]
    lignes = [
        "# Fourchette de prix",
        "",
        f"Modèle retenu : {NOMS[resultats['modele']]}, cible : {CIBLES[resultats['option']]}.",
        "",
        "Prédiction conforme : à chaque mise à jour de DVF, un second modèle, avec les memes "
        f"hyperparamètres, est entrainé sans les {MOIS_CALIBRATION} derniers mois publiés. Ses erreurs "
        "sur ces mois, que le modèle n'a pas appris, donnent les bornes de la fourchette autour de "
        "l'estimation du modèle déployé. Chaque borne exclut au plus la moitié du risque, d'un coté "
        "comme de l'autre, pour que la fourchette suive une estimation trop haute ou trop basse.",
        "",
        "Trois variantes : des bornes communes à toutes les ventes ; des bornes par groupe "
        "(appartement ou maison, Ile-de-France ou non) ; des bornes selon la difficulté de chaque "
        "vente. Pour la dernière, un modèle apprend l'erreur médiane attendue de chaque vente sur une "
        "moitié des ventes de calibration ; sur l'autre moitié, les erreurs divisées par cette "
        "difficulté donnent les bornes, qui sont ensuite multipliées par la difficulté de chaque vente "
        "estimée. La garantie de couverture reste la meme, mais la fourchette se resserre pour les "
        "ventes faciles et s'élargit pour les difficiles.",
        "",
        "| Dernière vente connue | Ventes d'entrainement | Ventes de calibration | Calibration depuis |",
        "|---|---:|---:|---|",
    ]
    for c in resultats["calibrations"]:
        lignes.append(
            f"| {c['derniere_vente']} | {nombre(c['entrainement'])} | "
            f"{nombre(c['calibration'])} | {c['debut_calibration']} |"
        )
    lignes += [
        "",
        "## Couverture sur la validation",
        "",
        "Couverture : part des vrais prix dans la fourchette. Largeur : largeur médiane de la "
        "fourchette, rapportée à l'estimation.",
        "",
        "| Méthode | Niveau visé | Couverture | Largeur | Largeur, 1er et 3e quartiles "
        "| Sous la fourchette | Au-dessus |",
        "|---|---:|---:|---:|---|---:|---:|",
    ]
    for cle, r in mesures.items():
        m, n = cle.rsplit("_", 1)
        e = r["ensemble"]
        lignes.append(
            f"| {METHODES[m]} | {n} % | {pourcent(e['couverture'])} | {pourcent(e['largeur'])} | "
            f"{pourcent(e['largeur_q1'])} à {pourcent(e['largeur_q3'])} | "
            f"{pourcent(e['sous_la_fourchette'])} | {pourcent(e['au_dessus'])} |"
        )
    parties = (
        ("Couverture par mois", "mois"),
        ("Couverture par groupe", "groupes"),
        ("Couverture par classe de difficulté prévue (1 : la plus facile)", "difficulte"),
    )
    for titre, partie in parties:
        cles = list(mesures)
        lignes += [
            "",
            f"## {titre}",
            "",
            "| | Ventes | "
            + " | ".join(f"{METHODES[k.rsplit('_', 1)[0]]}, {k.rsplit('_', 1)[1]} %" for k in cles)
            + " |",
            "|---|---:|" + "---:|" * len(cles),
        ]
        for k in mesures[cles[0]][partie]:
            valeurs = " | ".join(pourcent(mesures[c][partie][k]["couverture"]) for c in cles)
            lignes.append(f"| {k} | {nombre(mesures[cles[0]][partie][k]['ventes'])} | {valeurs} |")
    lignes += [
        "",
        "## Largeur de la fourchette à 80 %",
        "",
        "Largeur médiane rapportée à l'estimation.",
        "",
        "| | Par groupe | Selon la difficulté |",
        "|---|---:|---:|",
    ]
    for partie in ("groupes", "difficulte"):
        for k in mesures["groupe_80"][partie]:
            largeurs = " | ".join(
                pourcent(mesures[f"{m}_80"][partie][k]["largeur"]) for m in ("groupe", "difficulte")
            )
            nom_ligne = k if partie == "groupes" else f"difficulté {k}"
            lignes.append(f"| {nom_ligne} | {largeurs} |")
    RAPPORT.write_text("\n".join(lignes) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
