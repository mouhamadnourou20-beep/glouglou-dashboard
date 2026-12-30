"""Lecture tolérante des colonnes, nombres et dates, sans deviner les cas ambigus."""

import re
import unicodedata
from collections.abc import Iterable

import pandas as pd


# Mots sans importance dans un nom de colonne : « Chiffre d'affaires (FCFA) ».
MOTS_IGNORES = {"d", "de", "fcfa"}
MOTS_TOTAL = {"total", "totaux"}

MONNAIE = re.compile(r"\s*(?:f\s?cfa|cfa|xaf)$", re.IGNORECASE)
NOMBRE = re.compile(r"[+-]?(?:\d+|\d{1,3}(?: \d{3})+)(?:[.,]\d+)?")
# « 1,200 » peut vouloir dire 1200 ou 1,2 : on refuse plutôt que de deviner.
NOMBRE_AMBIGU = re.compile(r"[+-]?[1-9]\d{0,2}[.,]\d{3}")

DATE_JOUR_MOIS = re.compile(r"(\d{1,2})[/.\- ](\d{1,2})[/.\- ](\d{4}|\d{2})(?:[ T]+(.+))?")
DATE_ANNEE_MOIS = re.compile(r"(\d{4})[/.](\d{1,2})[/.](\d{1,2})(?:[ T]+(.+))?")
DATE_ISO = re.compile(r"\d{4}-\d{2}-\d{2}(?:[ T].*)?")
MOIS = {
    nom: numero
    for numero, noms in enumerate(
        (
            "janvier janv january jan",
            "fevrier fevr fev february feb",
            "mars march mar",
            "avril avr april apr",
            "mai may",
            "juin june jun",
            "juillet juil july jul",
            "aout august aug",
            "septembre sept september sep",
            "octobre oct october",
            "novembre nov november",
            "decembre dec december",
        ),
        start=1,
    )
    for nom in noms.split()
}
JOURS = {"lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"}
FUSEAU = re.compile(r"(:\d{2}(?:\.\d+)?)\s*(?:Z|[+-]\d{2}:?\d{2})$")


def _mots(texte: object) -> list[str]:
    decompose = unicodedata.normalize("NFKD", str(texte))
    sans_accent = "".join(c for c in decompose if not unicodedata.combining(c))
    return re.findall(r"[a-z0-9]+", sans_accent.lower())


def _cle_colonne(nom: object) -> tuple[str, ...]:
    return tuple(mot for mot in _mots(nom) if mot not in MOTS_IGNORES)


def est_vide(valeurs: pd.Series) -> pd.Series:
    return valeurs.isna() | valeurs.astype(str).str.strip().eq("")


def renommer_colonnes(donnees: pd.DataFrame, attendues: Iterable[str]) -> pd.DataFrame:
    """Ramène « Quantité » à « Quantite » s'il n'y a qu'une seule candidate."""
    nouveaux_noms: dict[object, str] = {}
    for attendue in attendues:
        if attendue in donnees.columns:
            continue
        candidates = [
            colonne
            for colonne in donnees.columns
            if _cle_colonne(colonne) == _cle_colonne(attendue)
        ]
        if len(candidates) == 1:
            nouveaux_noms[candidates[0]] = attendue
    return donnees.rename(columns=nouveaux_noms)


def retirer_totaux_finaux(donnees: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Écarte les lignes vides et de total en fin de tableau ; compte les totaux."""

    def est_total(valeur: object) -> bool:
        return isinstance(valeur, str) and bool(MOTS_TOTAL.intersection(_mots(valeur)[:1]))

    fin = len(donnees)
    totaux = 0
    while fin > 0:
        ligne = donnees.iloc[fin - 1]
        if not est_vide(ligne).all():
            # Une vraie vente a une date, même si son produit s'appelle « Total ».
            date = ligne["Date"]
            sans_date = pd.isna(date) or not str(date).strip() or est_total(date)
            if not (sans_date and ligne.map(est_total).any()):
                break
            totaux += 1
        fin -= 1
    return donnees.iloc[:fin].copy(), totaux


def convertir_nombres(valeurs: pd.Series) -> pd.Series:
    """Convertit « 1 200,50 FCFA » en 1200.5 ; l'illisible ou l'ambigu devient NaN."""

    def nettoyer(valeur: object) -> object:
        if not isinstance(valeur, str):
            return valeur
        texte = MONNAIE.sub("", re.sub(r"\s", " ", valeur).strip())
        if NOMBRE_AMBIGU.fullmatch(texte):
            return None
        if NOMBRE.fullmatch(texte):
            return texte.replace(" ", "").replace(",", ".")
        return texte

    return pd.to_numeric(valeurs.map(nettoyer), errors="coerce")


def _date_en_lettres(texte: str) -> str | None:
    """Lit « 1er août 2025 », avec ou sans jour de la semaine."""
    mots = [mot for mot in _mots(texte) if mot not in JOURS]
    if len(mots) != 3 or mots[1] not in MOIS:
        return None
    jour = mots[0].removesuffix("er")
    if not re.fullmatch(r"\d{1,2}", jour) or not re.fullmatch(r"\d{4}", mots[2]):
        return None
    return f"{mots[2]}-{MOIS[mots[1]]:02d}-{int(jour):02d}"


def convertir_dates(valeurs: pd.Series) -> pd.Series:
    """Lit les dates en ISO, en jour/mois/année ou avec le mois en lettres."""

    def vers_iso(valeur: object) -> str | None:
        if pd.isna(valeur) or isinstance(valeur, (bool, int, float)):
            return None
        texte = str(valeur).strip()
        if morceaux := DATE_JOUR_MOIS.fullmatch(texte):
            jour, mois, annee, heure = morceaux.groups()
            annee = annee if len(annee) == 4 else f"20{annee}"
        elif morceaux := DATE_ANNEE_MOIS.fullmatch(texte):
            annee, mois, jour, heure = morceaux.groups()
        if morceaux:
            texte = f"{annee}-{int(mois):02d}-{int(jour):02d}"
            if heure:
                texte += f" {heure}"
        if not DATE_ISO.fullmatch(texte):
            return _date_en_lettres(texte)
        # L'heure locale écrite dans le fichier suffit pour classer les ventes.
        return FUSEAU.sub(r"\1", texte)

    dates_iso = valeurs.map(vers_iso).astype(object)
    return pd.to_datetime(dates_iso, format="ISO8601", errors="coerce")
