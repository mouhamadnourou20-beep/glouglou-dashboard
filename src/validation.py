"""Validation des ventes sans modifier le tableau importé."""

from dataclasses import dataclass, field
from numbers import Number

import pandas as pd


COLONNES_OBLIGATOIRES = (
    "Date",
    "Produit",
    "Format",
    "Quantite",
    "Prix_unitaire_FCFA",
    "Chiffre_affaires_FCFA",
)
COLONNE_REMISE = "Remise_FCFA"
COLONNE_COUT_TOTAL = "Cout_produits_FCFA"
COLONNE_COUT_UNITAIRE = "Cout_unitaire_FCFA"


@dataclass
class RapportValidation:
    erreurs: list[str] = field(default_factory=list)
    avertissements: list[str] = field(default_factory=list)
    anomalies: pd.DataFrame = field(default_factory=pd.DataFrame)
    donnees_analyse: pd.DataFrame = field(default_factory=pd.DataFrame)
    benefice_disponible: bool = False

    @property
    def est_valide(self) -> bool:
        return not self.erreurs


def valider_ventes(donnees: pd.DataFrame) -> RapportValidation:
    """Contrôle les colonnes et valeurs, en créant une copie typée pour l'analyse."""
    rapport = RapportValidation()
    if donnees.empty:
        rapport.erreurs.append("Le fichier ne contient aucune ligne de vente.")
        return rapport

    colonnes_dupliquees = donnees.columns[donnees.columns.duplicated()].tolist()
    if colonnes_dupliquees:
        rapport.erreurs.append(
            "Le fichier contient des noms de colonnes en double : "
            + ", ".join(map(str, colonnes_dupliquees))
            + "."
        )
        return rapport

    colonnes_absentes = [
        colonne
        for colonne in COLONNES_OBLIGATOIRES
        if colonne not in donnees.columns
    ]
    if colonnes_absentes:
        rapport.erreurs.append(
            "Colonnes obligatoires manquantes : " + ", ".join(colonnes_absentes) + "."
        )
        return rapport

    copie = donnees.copy(deep=True)
    anomalies: list[dict[str, object]] = []

    def signaler(masque: pd.Series, message: str) -> None:
        positions = masque.fillna(False).to_numpy()
        for position, est_anomalie in enumerate(positions):
            if est_anomalie:
                anomalies.append(
                    {"Ligne": position + 2, "Anomalie": message}
                )

    cles_lignes = [
        tuple((type(valeur).__qualname__, repr(valeur)) for valeur in ligne)
        for ligne in copie.itertuples(index=False, name=None)
    ]
    doublons = pd.Series(cles_lignes, index=copie.index).duplicated(keep=False)
    if doublons.any():
        nombre = int(doublons.sum())
        rapport.avertissements.append(
            f"{nombre} lignes appartiennent à des doublons exacts ; "
            "elles sont signalées, mais ne sont pas supprimées."
        )
        signaler(
            doublons,
            "Ligne potentiellement dupliquée (à vérifier)",
        )

    for colonne in ("Produit", "Format"):
        valeur = copie[colonne]
        manquante = valeur.isna() | valeur.astype(str).str.strip().eq("")
        if manquante.any():
            rapport.erreurs.append(
                f"{int(manquante.sum())} valeur(s) manquante(s) dans « {colonne} »."
            )
            signaler(manquante, f"Valeur manquante : {colonne}")

    date_brute = copie["Date"]
    date_manquante = date_brute.isna() | date_brute.astype(str).str.strip().eq("")
    date_iso = date_brute.astype(str).str.strip().str.match(
        r"^\d{4}-\d{2}-\d{2}(?:$|[ T])"
    )
    dates = pd.to_datetime(
        date_brute.where(date_iso),
        errors="coerce",
    )
    dates_autres = pd.to_datetime(
        date_brute.where(~date_iso),
        errors="coerce",
        dayfirst=True,
    )
    date_numerique = date_brute.map(
        lambda valeur: isinstance(valeur, Number) and not isinstance(valeur, bool)
    )
    dates = dates.fillna(dates_autres).mask(date_numerique)
    dates_invalides = ~date_manquante & dates.isna()
    if date_manquante.any():
        rapport.erreurs.append(
            f"{int(date_manquante.sum())} valeur(s) manquante(s) dans « Date »."
        )
        signaler(date_manquante, "Date manquante")
    if dates_invalides.any():
        rapport.erreurs.append(
            f"{int(dates_invalides.sum())} date(s) illisible(s) dans la colonne « Date »."
        )
        signaler(dates_invalides, "Format de date non reconnu")
    copie["_date"] = dates

    valeurs_numeriques: dict[str, pd.Series] = {}
    for colonne in (
        "Quantite",
        "Prix_unitaire_FCFA",
        "Chiffre_affaires_FCFA",
    ):
        brut = copie[colonne]
        manquante = brut.isna() | brut.astype(str).str.strip().eq("")
        numerique = pd.to_numeric(brut, errors="coerce")
        infinie = numerique.isin([float("inf"), float("-inf")])
        invalide = ~manquante & (numerique.isna() | infinie)
        numerique = numerique.mask(infinie)
        if manquante.any():
            rapport.erreurs.append(
                f"{int(manquante.sum())} valeur(s) manquante(s) dans « {colonne} »."
            )
            signaler(manquante, f"Valeur manquante : {colonne}")
        if invalide.any():
            rapport.erreurs.append(
                f"{int(invalide.sum())} valeur(s) non numérique(s) dans « {colonne} »."
            )
            signaler(invalide, f"Valeur non numérique : {colonne}")
        valeurs_numeriques[colonne] = numerique
        copie[f"_{colonne}"] = numerique

    if COLONNE_REMISE in copie.columns:
        remise_brute = copie[COLONNE_REMISE]
        remise_manquante = (
            remise_brute.isna() | remise_brute.astype(str).str.strip().eq("")
        )
        remise = pd.to_numeric(remise_brute, errors="coerce")
        remise_infinie = remise.isin([float("inf"), float("-inf")])
        remise_invalide = ~remise_manquante & (
            remise.isna() | remise_infinie
        )
        remise = remise.mask(remise_infinie)
        if remise_manquante.any():
            rapport.erreurs.append(
                f"{int(remise_manquante.sum())} valeur(s) manquante(s) "
                f"dans « {COLONNE_REMISE} »."
            )
            signaler(remise_manquante, f"Valeur manquante : {COLONNE_REMISE}")
        if remise_invalide.any():
            rapport.erreurs.append(
                f"{int(remise_invalide.sum())} valeur(s) non numérique(s) "
                f"dans « {COLONNE_REMISE} »."
            )
            signaler(remise_invalide, f"Valeur non numérique : {COLONNE_REMISE}")
        remise_negative = remise.notna() & (remise < 0)
        if remise_negative.any():
            rapport.erreurs.append(
                f"{int(remise_negative.sum())} valeur(s) doivent être positives "
                f"ou nulles dans « {COLONNE_REMISE} »."
            )
            signaler(remise_negative, f"Remise négative : {COLONNE_REMISE}")
    else:
        remise = pd.Series(0.0, index=copie.index)
    copie["_discount"] = remise

    for colonne in ("Quantite", "Prix_unitaire_FCFA"):
        non_positive = valeurs_numeriques[colonne].notna() & (
            valeurs_numeriques[colonne] <= 0
        )
        if non_positive.any():
            rapport.erreurs.append(
                f"{int(non_positive.sum())} valeur(s) doivent être positives "
                f"dans « {colonne} »."
            )
            signaler(non_positive, f"Valeur non positive : {colonne}")

    quantite = valeurs_numeriques["Quantite"]
    prix = valeurs_numeriques["Prix_unitaire_FCFA"]
    chiffre_affaires = valeurs_numeriques["Chiffre_affaires_FCFA"]
    calculable = (
        quantite.notna()
        & prix.notna()
        & remise.notna()
        & chiffre_affaires.notna()
    )
    chiffre_affaires_attendu = quantite * prix - remise
    incoherent = calculable & (
        (chiffre_affaires - chiffre_affaires_attendu).abs() > 0.01
    )
    if incoherent.any():
        rapport.erreurs.append(
            f"{int(incoherent.sum())} chiffre(s) d'affaires ne correspondent pas "
            "à Quantite × Prix_unitaire_FCFA - Remise_FCFA."
        )
        signaler(
            incoherent,
            "Chiffre d'affaires incohérent avec quantité × prix - remise",
        )

    copie["_quantity"] = quantite
    copie["_unit_price"] = prix
    copie["_revenue"] = chiffre_affaires

    def lire_colonne_cout(colonne: str, libelle: str) -> tuple[pd.Series, bool]:
        cout_brut = copie[colonne]
        cout_manquant = cout_brut.isna() | cout_brut.astype(str).str.strip().eq("")
        cout = pd.to_numeric(cout_brut, errors="coerce")
        cout_invalide = (
            cout_manquant
            | cout.isna()
            | cout.isin([float("inf"), float("-inf")])
            | (cout < 0)
        )
        if cout_invalide.any():
            rapport.avertissements.append(
                f"La colonne « {colonne} » ({libelle}) est incomplète ou invalide ; "
                "ses coûts ne seront pas utilisés."
            )
            signaler(
                cout_invalide,
                f"Coût {libelle} manquant, non numérique, infini ou négatif",
            )
        return cout.mask(cout_invalide), not cout_invalide.any()

    cout_total: pd.Series | None = None
    if COLONNE_COUT_TOTAL in copie.columns:
        cout_fourni, cout_fourni_valide = lire_colonne_cout(
            COLONNE_COUT_TOTAL, "total"
        )
        if cout_fourni_valide:
            cout_total = cout_fourni

    if cout_total is None and COLONNE_COUT_UNITAIRE in copie.columns:
        cout_unitaire, cout_unitaire_valide = lire_colonne_cout(
            COLONNE_COUT_UNITAIRE, "unitaire"
        )
        if cout_unitaire_valide:
            cout_total = cout_unitaire * quantite
            if COLONNE_COUT_TOTAL in copie.columns:
                rapport.avertissements.append(
                    "Le coût total fourni n'était pas exploitable ; le coût total "
                    "est calculé à partir du coût unitaire validé et de la quantité."
                )

    if cout_total is None:
        if (
            COLONNE_COUT_TOTAL not in copie.columns
            and COLONNE_COUT_UNITAIRE not in copie.columns
        ):
            rapport.avertissements.append(
                "Aucun coût exploitable fourni : le bénéfice brut ne sera pas calculé."
            )
        else:
            rapport.avertissements.append(
                "Aucun coût complet exploitable : le bénéfice brut ne sera pas calculé."
            )
        copie["_cost_total"] = pd.Series(float("nan"), index=copie.index)
    else:
        copie["_cost_total"] = cout_total
        rapport.benefice_disponible = bool(cout_total.notna().all())

    rapport.donnees_analyse = copie
    rapport.anomalies = pd.DataFrame(anomalies, columns=["Ligne", "Anomalie"])
    return rapport
