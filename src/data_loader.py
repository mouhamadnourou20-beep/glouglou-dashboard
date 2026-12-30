"""Lecture en mémoire des fichiers de ventes importés."""

import io
import zipfile
from pathlib import Path
from typing import Protocol

import pandas as pd


MAX_UPLOAD_SIZE_MB = 10
MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024
MAX_EXCEL_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_EXCEL_ARCHIVE_FILES = 1000
FEUILLE_VENTES = "ventes"


class FichierImporte(Protocol):
    name: str

    def getvalue(self) -> bytes: ...


def _verifier_archive_excel(contenu: bytes) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(contenu)) as archive:
            fichiers = archive.infolist()
    except zipfile.BadZipFile as erreur:
        raise ValueError("Le fichier .xlsx n'est pas un classeur Excel valide.") from erreur

    taille_decompressee = sum(fichier.file_size for fichier in fichiers)
    if len(fichiers) > MAX_EXCEL_ARCHIVE_FILES:
        raise ValueError("Le classeur contient trop d'éléments pour être importé.")
    if taille_decompressee > MAX_EXCEL_UNCOMPRESSED_BYTES:
        raise ValueError(
            "Le contenu décompressé du classeur dépasse la limite autorisée de 50 Mo."
        )


def _lire_excel(contenu: bytes) -> pd.DataFrame:
    """Lit la feuille « Ventes » si elle existe, sinon la première feuille."""
    with pd.ExcelFile(io.BytesIO(contenu), engine="openpyxl") as classeur:
        feuille = next(
            (
                nom
                for nom in classeur.sheet_names
                if nom.strip().lower() == FEUILLE_VENTES
            ),
            classeur.sheet_names[0],
        )
        return pd.read_excel(classeur, sheet_name=feuille)


def charger_fichier(fichier: FichierImporte) -> pd.DataFrame:
    """Lit un CSV ou les ventes d'un XLSX sans enregistrer le fichier."""
    extension = Path(fichier.name).suffix.lower()
    if extension not in {".csv", ".xlsx"}:
        raise ValueError("Format non pris en charge : choisissez un fichier .xlsx ou .csv.")

    contenu = fichier.getvalue()
    if not contenu:
        raise ValueError("Le fichier est vide.")
    if len(contenu) > MAX_UPLOAD_SIZE_BYTES:
        raise ValueError(f"Le fichier dépasse la limite de {MAX_UPLOAD_SIZE_MB} Mo.")

    if extension == ".xlsx":
        _verifier_archive_excel(contenu)

    try:
        if extension == ".csv":
            # Tout est lu comme du texte : sinon « 1.200 » deviendrait 1,2 sans alerte.
            try:
                donnees = pd.read_csv(
                    io.BytesIO(contenu),
                    encoding="utf-8-sig",
                    sep=None,
                    engine="python",
                    dtype=str,
                )
            except UnicodeDecodeError:
                donnees = pd.read_csv(
                    io.BytesIO(contenu),
                    encoding="cp1252",
                    sep=None,
                    engine="python",
                    dtype=str,
                )
        else:
            donnees = _lire_excel(contenu)
    except ImportError as erreur:
        raise ValueError(
            "La lecture Excel nécessite la dépendance openpyxl. "
            "Installez les dépendances du projet."
        ) from erreur
    except (OSError, UnicodeDecodeError, ValueError, pd.errors.ParserError) as erreur:
        raise ValueError(
            "Le fichier ne peut pas être lu. Vérifiez son format et son contenu."
        ) from erreur

    if donnees.empty:
        raise ValueError("Le fichier ne contient aucune ligne de vente.")
    return donnees
