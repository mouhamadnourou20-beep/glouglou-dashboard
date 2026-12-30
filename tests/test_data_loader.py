import io

import pandas as pd
import pytest

from src.data_loader import MAX_UPLOAD_SIZE_BYTES, charger_fichier


class FichierTest:
    def __init__(self, name: str, contenu: bytes):
        self.name = name
        self._contenu = contenu

    def getvalue(self) -> bytes:
        return self._contenu


def test_charge_csv_utf8_avec_separateur_point_virgule():
    fichier = FichierTest(
        "ventes.csv",
        "Date;Produit\n2025-01-01;foléré\n".encode("utf-8"),
    )

    resultat = charger_fichier(fichier)

    assert list(resultat.columns) == ["Date", "Produit"]
    assert resultat.iloc[0]["Produit"] == "foléré"


def test_charge_csv_encode_en_cp1252():
    fichier = FichierTest(
        "ventes.csv",
        "Date;Produit\n2025-01-01;foléré\n".encode("cp1252"),
    )

    resultat = charger_fichier(fichier)

    assert resultat.iloc[0]["Produit"] == "foléré"


def test_charge_classeur_excel():
    contenu = io.BytesIO()
    pd.DataFrame({"Produit": ["foléré"]}).to_excel(
        contenu, index=False, engine="openpyxl"
    )
    fichier = FichierTest("ventes.xlsx", contenu.getvalue())

    resultat = charger_fichier(fichier)

    assert resultat.iloc[0]["Produit"] == "foléré"


def creer_classeur(feuilles: dict[str, pd.DataFrame]) -> FichierTest:
    contenu = io.BytesIO()
    with pd.ExcelWriter(contenu, engine="openpyxl") as classeur:
        for nom, donnees in feuilles.items():
            donnees.to_excel(classeur, sheet_name=nom, index=False)
    return FichierTest("ventes.xlsx", contenu.getvalue())


@pytest.mark.parametrize("nom_feuille", ["Ventes", " VENTES "])
def test_lit_la_feuille_ventes_meme_si_elle_n_est_pas_la_premiere(nom_feuille):
    fichier = creer_classeur(
        {
            "Lisez-moi": pd.DataFrame({"Description": ["Présentation"]}),
            nom_feuille: pd.DataFrame({"Produit": ["foléré"]}),
        }
    )

    resultat = charger_fichier(fichier)

    assert list(resultat.columns) == ["Produit"]


def test_lit_la_premiere_feuille_sans_feuille_ventes():
    fichier = creer_classeur(
        {
            "Janvier": pd.DataFrame({"Produit": ["foléré"]}),
            "Notes": pd.DataFrame({"Description": ["Présentation"]}),
        }
    )

    resultat = charger_fichier(fichier)

    assert list(resultat.columns) == ["Produit"]


@pytest.mark.parametrize(
    ("nom", "contenu", "message"),
    [
        ("ventes.xls", b"contenu", "Format non pris en charge"),
        ("ventes.csv", b"", "fichier est vide"),
    ],
)
def test_refuse_format_non_pris_en_charge_ou_fichier_vide(nom, contenu, message):
    with pytest.raises(ValueError, match=message):
        charger_fichier(FichierTest(nom, contenu))


def test_refuse_fichier_trop_volumineux():
    fichier = FichierTest("ventes.csv", b"x" * (MAX_UPLOAD_SIZE_BYTES + 1))

    with pytest.raises(ValueError, match="dépasse la limite"):
        charger_fichier(fichier)
