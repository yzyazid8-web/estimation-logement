"""Calendrier de publication de DVF : les ventes que l'on connait réellement à une date donnée."""

from datetime import date

import pandas as pd

MOIS_APRES_AVRIL = 5  # la mise à jour d'avril est utilisable à partir du 1er mai
MOIS_APRES_OCTOBRE = 11  # celle d'octobre à partir du 1er novembre


def derniere_vente_publiee(jour: date) -> date:
    """Date de la vente la plus récente que l'on peut connaitre le jour donné."""
    if jour.month >= MOIS_APRES_OCTOBRE:
        return date(jour.year, 6, 30)
    if jour.month >= MOIS_APRES_AVRIL:
        return date(jour.year - 1, 12, 31)
    return date(jour.year - 1, 6, 30)


def dernieres_ventes_publiees(dates: pd.Series) -> pd.Series:
    """La meme règle, pour une colonne de dates."""
    jours = pd.to_datetime(dates)
    connue = {j: pd.Timestamp(derniere_vente_publiee(j.date())) for j in jours.unique()}
    return jours.map(connue)
