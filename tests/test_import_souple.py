"""Fichiers imparfaits mais compréhensibles, tels qu'un commerçant les prépare."""

import pandas as pd
import pytest

from src.data_loader import charger_fichier
from src.validation import valider_ventes

ENTETE = "Date;Produit;Format;Quantite;Prix_unitaire_FCFA;Chiffre_affaires_FCFA"


class FichierCsv:
    name = "ventes.csv"

    def __init__(self, *lignes: str):
        self._contenu = "\n".join(lignes).encode("utf-8")

    def getvalue(self) -> bytes:
        return self._contenu


def valider(*lignes: str):
    return valider_ventes(charger_fichier(FichierCsv(*lignes)))


@pytest.mark.parametrize(
    "entete",
    [
        "date;PRODUIT;format;Quantité;Prix unitaire (FCFA);Chiffre d'affaires",
        " Date ;Produit;Format;quantite;prix_unitaire;Chiffre d’affaires FCFA",
    ],
)
def test_reconnait_les_noms_de_colonnes_proches(entete):
    rapport = valider(entete, "01/02/2025;foléré;33 cl;2;500;1000")

    assert rapport.erreurs == []
    assert rapport.donnees_analyse["_revenue"].tolist() == [1000]


def test_ne_choisit_pas_entre_deux_colonnes_proches():
    rapport = valider(
        "Date;Produit;Format;Quantité;QUANTITE;Prix_unitaire_FCFA;Chiffre_affaires_FCFA",
        "01/02/2025;foléré;33 cl;2;3;500;1000",
    )

    assert not rapport.est_valide
    assert "Quantite" in rapport.erreurs[0]


@pytest.mark.parametrize(
    ("texte", "attendu"),
    [
        ("1 200", 1200),
        ("1\u00a0200", 1200),
        ("1\u202f200", 1200),
        ("1200 FCFA", 1200),
        ("1 200 F CFA", 1200),
        ("1 200 000", 1200000),
        ("1200,50", 1200.5),
        ("1 200,5 fcfa", 1200.5),
    ],
)
def test_comprend_les_montants_ecrits_a_la_francaise(texte, attendu):
    rapport = valider(ENTETE, f"01/02/2025;foléré;33 cl;1;{texte};{texte}")

    assert rapport.erreurs == []
    assert rapport.donnees_analyse["_revenue"].tolist() == [attendu]


def test_comprend_une_quantite_avec_virgule():
    rapport = valider(ENTETE, "01/02/2025;foléré;vrac;1,5;1000;1500")

    assert rapport.erreurs == []
    assert rapport.donnees_analyse["_quantity"].tolist() == [1.5]


@pytest.mark.parametrize("texte", ["1,200", "1.200", "12 00", "1 2", "12 euros"])
def test_refuse_un_montant_ambigu_au_lieu_de_deviner(texte):
    rapport = valider(ENTETE, f"01/02/2025;foléré;33 cl;1;{texte};{texte}")

    assert not rapport.est_valide


@pytest.mark.parametrize(
    "ligne_total",
    ["TOTAL;;;3;;1500", ";Total général;;3;;1500", ";;;;Total :;1 500 FCFA"],
)
def test_ignore_la_ligne_total_finale_et_le_signale(ligne_total):
    rapport = valider(
        ENTETE,
        "01/02/2025;foléré;33 cl;1;500;500",
        "02/02/2025;kossam;33 cl;2;500;1000",
        ligne_total,
        ";;;;;",
    )

    assert rapport.erreurs == []
    assert rapport.donnees_analyse["_revenue"].sum() == 1500
    assert any("ligne(s) de total" in texte for texte in rapport.avertissements)


def test_conserve_une_vente_dont_le_produit_s_appelle_total():
    rapport = valider(ENTETE, "01/02/2025;Total;33 cl;1;500;500")

    assert rapport.est_valide
    assert len(rapport.donnees_analyse) == 1


def test_une_vente_finale_sans_date_reste_une_erreur():
    rapport = valider(
        ENTETE,
        "01/02/2025;foléré;33 cl;1;500;500",
        ";kossam;33 cl;2;500;1000",
    )

    assert not rapport.est_valide


def test_fichier_ne_contenant_qu_un_total_est_refuse():
    rapport = valider(ENTETE, "TOTAL;;;;;1500")

    assert not rapport.est_valide


def test_comprend_des_dates_de_formats_differents():
    rapport = valider(
        ENTETE,
        "01/02/2025;a;b;1;1;1",
        "2025-02-03;a;b;1;1;1",
        "15-03-2025;a;b;1;1;1",
        "16.03.2025;a;b;1;1;1",
        "17/03/25;a;b;1;1;1",
        "18/03/2025 14:30;a;b;1;1;1",
        "2025-07-01T10:00:00+01:00;a;b;1;1;1",
    )

    assert rapport.erreurs == []
    assert rapport.donnees_analyse["_date"].dt.strftime("%Y-%m-%d").tolist() == [
        "2025-02-01",
        "2025-02-03",
        "2025-03-15",
        "2025-03-16",
        "2025-03-17",
        "2025-03-18",
        "2025-07-01",
    ]


@pytest.mark.parametrize(
    "texte",
    ["2025/08/01", "1 août 2025", "1er aout 2025", "vendredi 1 août 2025", "1 August 2025"],
)
def test_comprend_les_dates_annee_en_tete_ou_mois_en_lettres(texte):
    rapport = valider(ENTETE, f"{texte};a;b;1;1;1")

    assert rapport.erreurs == []
    assert rapport.donnees_analyse["_date"].tolist() == [pd.Timestamp("2025-08-01")]


@pytest.mark.parametrize("texte", ["03/15/2025", "31/02/2025", "2025-13-01"])
def test_refuse_une_date_impossible_en_jour_mois_annee(texte):
    rapport = valider(ENTETE, f"{texte};a;b;1;1;1")

    assert not rapport.est_valide


def test_remise_vide_compte_pour_zero_et_est_signalee():
    rapport = valider(
        ENTETE + ";Remise_FCFA",
        "01/02/2025;foléré;33 cl;2;500;1000;",
        "02/02/2025;foléré;33 cl;2;500;900;100",
    )

    assert rapport.erreurs == []
    assert rapport.donnees_analyse["_discount"].tolist() == [0, 100]
    assert any("remise(s) vide(s)" in texte for texte in rapport.avertissements)


def test_remise_vide_ne_cache_pas_un_chiffre_d_affaires_incoherent():
    rapport = valider(
        ENTETE + ";Remise_FCFA", "01/02/2025;foléré;33 cl;2;500;900;"
    )

    assert not rapport.est_valide


def test_couts_ecrits_a_la_francaise_sont_utilises():
    rapport = valider(
        ENTETE + ";Coût unitaire", "01/02/2025;foléré;33 cl;2;500;1000;1 200 FCFA"
    )

    assert rapport.benefice_disponible
    assert rapport.donnees_analyse["_cost_total"].tolist() == [2400]


def test_le_tableau_importe_n_est_pas_modifie():
    donnees = pd.DataFrame(
        {
            "Date": ["01/02/2025", "TOTAL"],
            "Produit": ["foléré", None],
            "Format": ["33 cl", None],
            "Quantité": ["1", None],
            "Prix unitaire": ["1 200", None],
            "Chiffre d'affaires": ["1 200", "1 200"],
        }
    )
    original = donnees.copy(deep=True)

    assert valider_ventes(donnees).est_valide
    pd.testing.assert_frame_equal(donnees, original)
