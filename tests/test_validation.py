import pandas as pd
import pytest

from src.analytics import calculer_indicateurs
from src.validation import valider_ventes


def ventes_valides():
    return pd.DataFrame(
        {
            "Date": ["2025-01-01", "2025-01-02"],
            "Produit": ["foléré", "kossam"],
            "Format": ["33 cl", "50 cl"],
            "Quantite": [2, 1],
            "Prix_unitaire_FCFA": [1000, 1500],
            "Chiffre_affaires_FCFA": [2000, 1500],
            "Quartier": ["Akwa", "Deido"],
        }
    )


def test_valide_schema_et_preserve_les_donnees_originales():
    donnees = ventes_valides()
    original = donnees.copy(deep=True)

    rapport = valider_ventes(donnees)

    assert rapport.est_valide
    assert donnees.equals(original)
    assert rapport.donnees_analyse["_date"].notna().all()
    assert any("Aucun coût" in texte for texte in rapport.avertissements)
    assert not rapport.benefice_disponible


def test_signale_colonnes_absentes():
    rapport = valider_ventes(pd.DataFrame({"Date": ["2025-01-01"]}))

    assert not rapport.est_valide
    assert "Produit" in rapport.erreurs[0]


def test_signale_les_doublons_sans_les_supprimer():
    donnees = ventes_valides()
    donnees.loc[1] = donnees.loc[0]

    rapport = valider_ventes(donnees)

    assert rapport.est_valide
    assert any("doublons exacts" in texte for texte in rapport.avertissements)


def test_signale_chiffre_affaires_incoherent():
    donnees = ventes_valides()
    donnees.loc[1, "Chiffre_affaires_FCFA"] = 999

    rapport = valider_ventes(donnees)

    assert not rapport.est_valide
    assert any("ne correspondent pas" in texte for texte in rapport.erreurs)


def test_chiffre_affaires_sans_remise():
    donnees = ventes_valides().iloc[[0]].copy()

    rapport = valider_ventes(donnees)

    assert rapport.est_valide
    assert rapport.donnees_analyse["_discount"].tolist() == [0.0]
    assert rapport.donnees_analyse["_revenue"].tolist() == [2000]


def test_chiffre_affaires_tient_compte_de_la_remise():
    donnees = ventes_valides().iloc[[0]].copy()
    donnees["Remise_FCFA"] = [250]
    donnees["Chiffre_affaires_FCFA"] = [1750]

    rapport = valider_ventes(donnees)

    assert rapport.est_valide
    assert rapport.donnees_analyse["_discount"].tolist() == [250]
    assert rapport.donnees_analyse["_revenue"].tolist() == [1750]


def test_signale_un_chiffre_affaires_incoherent_apres_remise():
    donnees = ventes_valides().iloc[[0]].copy()
    donnees["Remise_FCFA"] = [250]
    donnees["Chiffre_affaires_FCFA"] = [1800]

    rapport = valider_ventes(donnees)

    assert not rapport.est_valide
    assert any("ne correspondent pas" in texte for texte in rapport.erreurs)


def test_ventes_reelles_avec_remise_ne_sont_pas_signalees_a_tort():
    configurations = [
        (6, 800, 150, 7),
        (8, 500, 100, 3),
        (6, 500, 100, 11),
        (6, 200, 50, 12),
        (8, 1200, 300, 4),
        (6, 1200, 200, 3),
        (10, 800, 250, 1),
        (8, 200, 50, 2),
        (6, 2000, 350, 1),
        (10, 200, 50, 1),
        (8, 2000, 500, 1),
        (10, 1200, 350, 1),
        (8, 800, 200, 3),
    ]
    ventes = [
        (quantite, prix, remise, quantite * prix - remise)
        for quantite, prix, remise, nombre in configurations
        for _ in range(nombre)
    ]
    donnees = pd.DataFrame(
        {
            "Date": pd.date_range("2025-01-01", periods=len(ventes)).astype(str),
            "Produit": [f"produit-{index}" for index in range(len(ventes))],
            "Format": ["33 cl"] * len(ventes),
            "Quantite": [vente[0] for vente in ventes],
            "Prix_unitaire_FCFA": [vente[1] for vente in ventes],
            "Remise_FCFA": [vente[2] for vente in ventes],
            "Chiffre_affaires_FCFA": [vente[3] for vente in ventes],
        }
    )

    assert (
        donnees["Chiffre_affaires_FCFA"]
        != donnees["Quantite"] * donnees["Prix_unitaire_FCFA"]
    ).sum() == 50

    rapport = valider_ventes(donnees)

    assert rapport.est_valide
    assert rapport.donnees_analyse["_revenue"].tolist() == donnees[
        "Chiffre_affaires_FCFA"
    ].tolist()
    assert not rapport.anomalies["Anomalie"].str.contains(
        "Chiffre d'affaires incohérent", regex=False
    ).any()


def test_cout_total_fourni_est_utilise_directement():
    donnees = ventes_valides().iloc[[0]].copy()
    donnees["Cout_produits_FCFA"] = [700]
    donnees["Cout_unitaire_FCFA"] = [999]

    rapport = valider_ventes(donnees)
    indicateurs = calculer_indicateurs(rapport.donnees_analyse)

    assert rapport.benefice_disponible
    assert rapport.donnees_analyse["_cost_total"].tolist() == [700]
    assert indicateurs["benefice_brut"] == 1300.0


def test_cout_total_reel_du_classeur_est_utilise_sans_multiplication():
    donnees = ventes_valides().iloc[[0]].copy()
    donnees["Quantite"] = [1]
    donnees["Prix_unitaire_FCFA"] = [500]
    donnees["Chiffre_affaires_FCFA"] = [500]
    donnees["Cout_produits_FCFA"] = [260]

    rapport = valider_ventes(donnees)
    indicateurs = calculer_indicateurs(rapport.donnees_analyse)

    assert rapport.benefice_disponible
    assert rapport.donnees_analyse["_cost_total"].tolist() == [260]
    assert indicateurs["benefice_brut"] == 240.0


def test_cout_unitaire_est_multiplie_par_la_quantite():
    donnees = ventes_valides().iloc[[0]].copy()
    donnees["Cout_unitaire_FCFA"] = [400]

    rapport = valider_ventes(donnees)
    indicateurs = calculer_indicateurs(rapport.donnees_analyse)

    assert rapport.benefice_disponible
    assert rapport.donnees_analyse["_cost_total"].tolist() == [800]
    assert indicateurs["benefice_brut"] == 1200.0


def test_sans_information_de_cout_le_benefice_est_indisponible():
    rapport = valider_ventes(ventes_valides().iloc[[0]].copy())
    indicateurs = calculer_indicateurs(rapport.donnees_analyse)

    assert not rapport.benefice_disponible
    assert indicateurs["benefice_brut"] is None
    assert any("Aucun coût exploitable" in texte for texte in rapport.avertissements)


@pytest.mark.parametrize("cout", [None, "inconnu"])
def test_cout_total_manquant_ou_invalide_est_signale_sans_benefice(cout):
    donnees = ventes_valides().iloc[[0]].copy()
    donnees["Cout_produits_FCFA"] = pd.Series([cout], index=donnees.index, dtype=object)

    rapport = valider_ventes(donnees)
    indicateurs = calculer_indicateurs(rapport.donnees_analyse)

    assert rapport.est_valide
    assert not rapport.benefice_disponible
    assert indicateurs["benefice_brut"] is None
    assert rapport.donnees_analyse["_cost_total"].isna().all()
    assert not rapport.anomalies.empty
    assert any("Cout_produits_FCFA" in texte for texte in rapport.avertissements)


@pytest.mark.parametrize(
    ("colonne", "valeur", "message"),
    [
        ("Quantite", None, "valeur(s) manquante(s)"),
        ("Prix_unitaire_FCFA", "inconnu", "valeur(s) non numérique(s)"),
        ("Chiffre_affaires_FCFA", None, "valeur(s) manquante(s)"),
        ("Remise_FCFA", None, "valeur(s) manquante(s)"),
        ("Remise_FCFA", "inconnue", "valeur(s) non numérique(s)"),
    ],
)
def test_signale_valeurs_financieres_manquantes_ou_invalides(
    colonne, valeur, message
):
    donnees = ventes_valides().iloc[[0]].copy()
    if colonne == "Remise_FCFA":
        donnees[colonne] = [0]
    donnees[colonne] = donnees[colonne].astype(object)
    donnees.loc[donnees.index[0], colonne] = valeur

    rapport = valider_ventes(donnees)

    assert not rapport.est_valide
    assert any(message in texte for texte in rapport.erreurs)


def test_signale_dates_illisibles_valeurs_manquantes_et_montants_non_positifs():
    donnees = ventes_valides()
    donnees.loc[0, "Date"] = "pas une date"
    donnees.loc[0, "Produit"] = None
    donnees.loc[0, "Quantite"] = 0
    donnees.loc[1, "Prix_unitaire_FCFA"] = -10

    rapport = valider_ventes(donnees)

    assert not rapport.est_valide
    assert any("date(s) illisible(s)" in texte for texte in rapport.erreurs)
    assert any("valeur(s) manquante(s)" in texte for texte in rapport.erreurs)
    assert any("doivent être positives" in texte for texte in rapport.erreurs)


def test_calcul_benefice_uniquement_si_tous_les_couts_sont_valides():
    donnees = ventes_valides()
    donnees["Cout_unitaire_FCFA"] = [400, 500]

    rapport = valider_ventes(donnees)

    assert rapport.benefice_disponible
    assert rapport.est_valide

    donnees.loc[1, "Cout_unitaire_FCFA"] = None
    rapport_incomplet = valider_ventes(donnees)
    assert not rapport_incomplet.benefice_disponible


def test_ne_calcul_pas_de_benefice_avec_un_cout_negatif():
    donnees = ventes_valides()
    donnees["Cout_unitaire_FCFA"] = [400, -1]

    rapport = valider_ventes(donnees)

    assert not rapport.benefice_disponible
    assert rapport.donnees_analyse["_cost_total"].isna().any()
