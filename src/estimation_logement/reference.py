"""Référence métier : prix local récent au m² multiplié par la surface."""

from collections import defaultdict

import duckdb

from estimation_logement import RACINE
from estimation_logement.mesures import resume

RAPPORT = RACINE / "reports" / "jeu_de_donnees.md"
PERIODES = ("apprentissage", "validation", "test")
# le tableau des étapes montre aussi l'historique (janvier à mars 2021), retiré à la dernière étape
COLONNES_ETAPES = ("historique", *PERIODES)
ILE_DE_FRANCE = ("75", "77", "78", "91", "92", "93", "94", "95")


def mesurer_reference(con: duckdb.DuckDBPyConnection, periode: str = "validation") -> list[dict]:
    """Mesures de la référence par groupe, sur les ventes qui ont un prix local récent."""
    if periode == "test":
        raise PermissionError("le test est verrouillé")
    idf = ", ".join(f"'{d}'" for d in ILE_DE_FRANCE)
    lignes = con.execute(
        f"select type_local, code_departement in ({idf}) as idf, prix, prix_m2_local * surface "
        f"from jeu where periode = ? and prix_m2_local is not null",
        [periode],
    ).fetchall()
    groupes: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for type_local, idf_, vrai, estime in lignes:
        zone = "Ile-de-France" if idf_ else "hors Ile-de-France"
        for cle in ("ensemble", type_local, f"{type_local}, {zone}"):
            groupes[cle].append((vrai, estime))
    resultats = []
    for cle in sorted(groupes, key=lambda c: (c != "ensemble", c)):
        vrais, estimes = zip(*groupes[cle], strict=True)
        resultats.append({"groupe": cle, "ventes": len(vrais), **resume(vrais, estimes)})
    return resultats


def couverture(con: duckdb.DuckDBPyConnection) -> list[tuple]:
    return con.execute(
        "select periode, count(*), "
        "avg((source_local = 'commune')::int), avg((source_local = 'departement')::int), "
        "avg((source_local is null)::int) from jeu group by periode"
    ).fetchall()


def nombre(n: float) -> str:
    return f"{n:,.0f}".replace(",", " ")


def pourcent(x: float) -> str:
    return f"{100 * x:.1f} %".replace(".", ",")


def ecrire_rapport(con: duckdb.DuckDBPyConnection, comptes: list[tuple[str, str, int]]) -> None:
    etapes = list(dict.fromkeys(e for e, _, _ in comptes))
    par = {(e, p): n for e, p, n in comptes}
    lignes = [
        "# Jeu de données et référence",
        "",
        "## Ventes par période",
        "",
        "Apprentissage : avril 2021 à juin 2022. Validation : second semestre 2022. "
        "Test verrouillé : 2023 à 2025. Janvier à mars 2021 servent seulement d'historique au prix "
        "local récent.",
        "",
        "| Étape | " + " | ".join(COLONNES_ETAPES) + " |",
        "|---|" + "---:|" * len(COLONNES_ETAPES),
    ]
    for e in etapes:
        lignes.append(
            f"| {e} | " + " | ".join(nombre(par.get((e, p), 0)) for p in COLONNES_ETAPES) + " |"
        )
    lignes += [
        "",
        "## Prix local récent",
        "",
        "Prix médian au m2 des ventes de la même commune et du même type de bien, sur les 12 mois "
        "précédant la vente (ventes strictement antérieures), ou du département quand la commune en "
        "compte moins de 10.",
        "",
        "| Période | Ventes | Commune | Département | Aucun |",
        "|---|---:|---:|---:|---:|",
    ]
    for p, n, c, d, a in sorted(couverture(con), key=lambda r: PERIODES.index(r[0])):
        lignes.append(f"| {p} | {nombre(n)} | {pourcent(c)} | {pourcent(d)} | {pourcent(a)} |")
    lignes += [
        "",
        "## Référence métier sur la validation",
        "",
        "Prix estimé = prix local récent au m² × surface. MdAPE : erreur médiane en % ; PE10 et "
        "PE20 : part des estimations à moins de 10 % et 20 % du prix ; biais : erreur relative "
        "médiane (positive quand on surestime).",
        "",
        "| Groupe | Ventes | MdAPE | PE10 | PE20 | Biais |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in mesurer_reference(con):
        lignes.append(
            f"| {r['groupe']} | {nombre(r['ventes'])} | {pourcent(r['mdape'])} | "
            f"{pourcent(r['pe10'])} | {pourcent(r['pe20'])} | {pourcent(r['biais'])} |"
        )
    RAPPORT.parent.mkdir(parents=True, exist_ok=True)
    RAPPORT.write_text("\n".join(lignes) + "\n", encoding="utf-8")
