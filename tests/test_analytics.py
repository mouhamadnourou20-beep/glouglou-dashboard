import pandas as pd

from src.analytics import (
    calculer_indicateurs,
    recommander,
    ventes_par_mois,
    ventes_par_paiement,
)
from src.validation import valider_ventes


def test_indicateurs_et_mois_francais():
    donnees = pd.DataFrame(
        {
            "Date": ["2025-01-01", "2025-02-01"],
            "Produit": ["foléré", "kossam"],
            "Format": ["33 cl", "50 cl"],
            "Quantite": [2, 1],
            "Prix_unitaire_FCFA": [1000, 1500],
            "Chiffre_affaires_FCFA": [2000, 1500],
            "Cout_unitaire_FCFA": [400, 500],
        }
    )
    analyse = valider_ventes(donnees).donnees_analyse

    indicateurs = calculer_indicateurs(analyse)

    assert indicateurs == {
        "chiffre_affaires": 3500.0,
        "transactions": 2,
        "quantite": 3.0,
        "benefice_brut": 2200.0,
    }
    assert ventes_par_mois(analyse)["Mois"].tolist() == ["janvier 2025", "février 2025"]


def test_recommandations_attendent_trente_transactions():
    analyse = valider_ventes(
        pd.DataFrame(
            {
                "Date": ["2025-01-01"],
                "Produit": ["foléré"],
                "Format": ["33 cl"],
                "Quantite": [1],
                "Prix_unitaire_FCFA": [1000],
                "Chiffre_affaires_FCFA": [1000],
            }
        )
    ).donnees_analyse

    pistes = recommander(analyse)

    assert len(pistes) == 1
    assert "30 transactions" in pistes[0]


def test_recommandations_decrivent_la_periode_a_partir_de_trente_ventes():
    donnees = pd.DataFrame(
        {
            "Date": [
                pd.Timestamp("2025-01-01") + pd.Timedelta(days=index % 14)
                for index in range(30)
            ],
            "Produit": [("foléré", "kossam", "baobab")[index % 3] for index in range(30)],
            "Format": ["33 cl" if index % 2 else "50 cl" for index in range(30)],
            "Quantite": [index + 1 for index in range(30)],
            "Prix_unitaire_FCFA": [1000] * 30,
            "Chiffre_affaires_FCFA": [(index + 1) * 1000 for index in range(30)],
        }
    )
    rapport = valider_ventes(donnees)

    pistes = recommander(rapport.donnees_analyse)

    assert rapport.est_valide
    assert any("30 transactions" in piste for piste in pistes)
    assert any("ne prédisent pas les ventes futures" in piste for piste in pistes)


def test_colonne_paiement_facultative_accepte_des_valeurs_inhabituelles():
    donnees = pd.DataFrame(
        {
            "Date": ["2025-01-01", "2025-01-02"],
            "Produit": ["foléré", "kossam"],
            "Format": ["33 cl", "50 cl"],
            "Quantite": [1, 1],
            "Prix_unitaire_FCFA": [1000, 1500],
            "Chiffre_affaires_FCFA": [1000, 1500],
            "Mode_paiement": [["Mobile Money"], None],
        }
    )
    analyse = valider_ventes(donnees).donnees_analyse

    paiements = ventes_par_paiement(analyse)

    assert len(paiements) == 1
    assert "Mobile Money" in paiements.iloc[0]["Mode_paiement"]
