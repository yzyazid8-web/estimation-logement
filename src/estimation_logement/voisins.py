"""Prix des ventes voisines : les plus proches ventes déjà publiées, du meme type de bien."""

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from estimation_logement.publication import dernieres_ventes_publiees

RAYON_TERRE_M = 6_371_000


def coordonnees(latitude: pd.Series, longitude: pd.Series) -> np.ndarray:
    """Position en mètres dans l'espace : la distance en ligne droite y est juste partout, y compris
    outre-mer, alors qu'un degré de longitude n'a pas la meme longueur à Lille et à Nice."""
    lat, lon = np.radians(latitude.to_numpy(float)), np.radians(longitude.to_numpy(float))
    return RAYON_TERRE_M * np.column_stack(
        [np.cos(lat) * np.cos(lon), np.cos(lat) * np.sin(lon), np.sin(lat)]
    )


def prix_voisins(
    ventes: pd.DataFrame, k: int, fenetre_mois: int, debut: pd.Timestamp
) -> pd.DataFrame:
    """Prix médian au m2 des `k` ventes les plus proches et rayon qui les contient, pour chaque vente
    conclue à partir de `debut`.

    Le calcul se fait mise à jour par mise à jour de DVF : toutes les ventes conclues entre deux mises
    à jour voient la meme liste, celle des derniers mois publiés. Une vente ne voit donc ni les ventes
    pas encore publiées, ni elle-meme.
    """
    dates = pd.to_datetime(ventes.date_mutation)
    connue = dernieres_ventes_publiees(dates)
    position = coordonnees(ventes.latitude, ventes.longitude)
    prix_m2 = ventes.prix_m2.to_numpy(float)
    m2 = np.full(len(ventes), np.nan)
    rayon = np.full(len(ventes), np.nan)
    for type_local in ventes.type_local.unique():
        du_type = (ventes.type_local == type_local).to_numpy()
        for fin in sorted(connue[du_type & (dates >= debut).to_numpy()].unique()):
            publiees = np.flatnonzero(
                du_type & (dates > fin - pd.DateOffset(months=fenetre_mois)) & (dates <= fin)
            )
            cibles = np.flatnonzero(du_type & (connue == fin) & (dates >= debut))
            if len(publiees) == 0:
                continue
            distance, voisin = cKDTree(position[publiees]).query(
                position[cibles], k=range(1, min(k, len(publiees)) + 1), workers=-1
            )
            m2[cibles] = np.median(prix_m2[publiees][voisin], axis=1)
            rayon[cibles] = distance[:, -1]
    resultat = pd.DataFrame(
        {"id_mutation": ventes.id_mutation, "m2_voisins": m2, "rayon_voisins": rayon}
    )
    return resultat[(dates >= debut).to_numpy()]
