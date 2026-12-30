"""Indicateurs, agrégations et pistes commerciales descriptives."""

import pandas as pd


JOURS_FRANCAIS = (
    "Lundi",
    "Mardi",
    "Mercredi",
    "Jeudi",
    "Vendredi",
    "Samedi",
    "Dimanche",
)
MOIS_FRANCAIS = (
    "janvier",
    "février",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "août",
    "septembre",
    "octobre",
    "novembre",
    "décembre",
)


def calculer_indicateurs(donnees: pd.DataFrame) -> dict[str, float | int | None]:
    chiffre_affaires = float(donnees["_revenue"].sum())
    quantite = float(donnees["_quantity"].sum())
    benefice: float | None = None
    if "_cost_total" in donnees.columns and donnees["_cost_total"].notna().all():
        benefice = float((donnees["_revenue"] - donnees["_cost_total"]).sum())
    return {
        "chiffre_affaires": chiffre_affaires,
        "transactions": int(len(donnees)),
        "quantite": quantite,
        "benefice_brut": benefice,
    }


def ventes_par_produit(donnees: pd.DataFrame) -> pd.DataFrame:
    return (
        donnees.groupby("Produit", as_index=False)["_revenue"]
        .sum()
        .rename(
            columns={
                "_revenue": "Chiffre_affaires_FCFA",
            }
        )
        .sort_values("Chiffre_affaires_FCFA", ascending=False)
    )


def ventes_par_jour(donnees: pd.DataFrame) -> pd.DataFrame:
    resultat = donnees.assign(_weekday=donnees["_date"].dt.day_of_week)
    resultat = (
        resultat.groupby("_weekday", as_index=False)["_revenue"]
        .sum()
        .rename(columns={"_revenue": "Chiffre_affaires_FCFA"})
    )
    resultat["Jour"] = resultat["_weekday"].map(dict(enumerate(JOURS_FRANCAIS)))
    return resultat.sort_values("_weekday").drop(columns="_weekday")


def ventes_par_mois(donnees: pd.DataFrame) -> pd.DataFrame:
    resultat = donnees.assign(
        _month=donnees["_date"].dt.to_period("M").dt.to_timestamp()
    )
    resultat = (
        resultat.groupby("_month", as_index=False)["_revenue"]
        .sum()
        .rename(columns={"_revenue": "Chiffre_affaires_FCFA"})
        .sort_values("_month")
    )
    resultat["Mois"] = resultat["_month"].map(
        lambda date: f"{MOIS_FRANCAIS[date.month - 1]} {date.year}"
    )
    return resultat.drop(columns="_month")


def ventes_par_paiement(donnees: pd.DataFrame) -> pd.DataFrame:
    if "Mode_paiement" not in donnees.columns:
        return pd.DataFrame(columns=["Mode_paiement", "Chiffre_affaires_FCFA"])
    paiements = donnees.loc[
        donnees["Mode_paiement"].notna(),
        ["Mode_paiement", "_revenue"],
    ].copy()
    paiements["_payment_label"] = paiements["Mode_paiement"].astype(str)
    return (
        paiements.groupby("_payment_label", as_index=False)["_revenue"]
        .sum()
        .rename(
            columns={
                "_payment_label": "Mode_paiement",
                "_revenue": "Chiffre_affaires_FCFA",
            }
        )
    )


def ventes_par_format(donnees: pd.DataFrame) -> pd.DataFrame:
    return (
        donnees.groupby("Format", as_index=False)["_revenue"]
        .sum()
        .rename(columns={"_revenue": "Chiffre_affaires_FCFA"})
        .sort_values("Chiffre_affaires_FCFA", ascending=False)
    )


def recommander(donnees: pd.DataFrame) -> list[str]:
    """Produit des pistes descriptives seulement à partir de 30 transactions."""
    if len(donnees) < 30:
        return [
            "Au moins 30 transactions sont nécessaires pour afficher des pistes "
            "commerciales."
        ]
    if donnees.empty:
        return []

    debut = donnees["_date"].min().date()
    fin = donnees["_date"].max().date()
    periode = f"{debut:%d/%m/%Y} au {fin:%d/%m/%Y}"
    pistes = [
        f"Pistes basées sur {len(donnees)} transactions, du {periode}. "
        "Elles sont à tester et ne prédisent pas les ventes futures."
    ]

    produits = ventes_par_produit(donnees)
    if not produits.empty:
        produit_top = produits.iloc[0]["Produit"]
        ca_top = float(produits.iloc[0]["Chiffre_affaires_FCFA"])
        pistes.append(
            f"« {produit_top} » génère le chiffre d'affaires observé le plus élevé "
            f"({_formater_nombre(ca_top)} FCFA) ; vous pourriez tester une mise en "
            "avant de ce produit."
        )

    jours = ventes_par_jour(donnees)
    if not jours.empty:
        jour_top = jours.sort_values(
            "Chiffre_affaires_FCFA", ascending=False
        ).iloc[0]["Jour"]
        pistes.append(
            f"Le {jour_top.lower()} est le jour de semaine le plus performant "
            "sur cette période ; comparez cette tendance sur une période plus longue."
        )

    quantites = (
        donnees.groupby("Produit")["_quantity"]
        .sum()
        .sort_values(ascending=False)
    )
    if not quantites.empty:
        produit_volume = quantites.index[0]
        pistes.append(
            f"« {produit_volume} » a le volume vendu observé le plus élevé ; "
            "ajuster légèrement les quantités préparées peut être une piste à tester."
        )

    derniere_date = donnees["_date"].max().normalize()
    if (derniere_date - donnees["_date"].min().normalize()).days >= 13:
        ventes_jour = donnees.groupby(donnees["_date"].dt.normalize())["_revenue"].sum()
        fin_periode = derniere_date
        debut_periode = fin_periode - pd.Timedelta(days=6)
        fin_precedente = debut_periode - pd.Timedelta(days=1)
        debut_precedente = fin_precedente - pd.Timedelta(days=6)
        recente = float(
            ventes_jour.reindex(
                pd.date_range(debut_periode, fin_periode, freq="D"),
                fill_value=0,
            ).sum()
        )
        precedente = float(
            ventes_jour.reindex(
                pd.date_range(debut_precedente, fin_precedente, freq="D"),
                fill_value=0,
            ).sum()
        )
        if precedente > 0 and recente <= precedente * 0.8:
            baisse = (1 - recente / precedente) * 100
            pistes.append(
                f"Le chiffre d'affaires des 7 derniers jours observés est en baisse "
                f"d'environ {baisse:.0f} % par rapport aux 7 jours précédents ; "
                "vérifiez les causes possibles avant d'ajuster votre offre."
            )
    return pistes


def _formater_nombre(valeur: float) -> str:
    return f"{valeur:,.0f}".replace(",", " ")
