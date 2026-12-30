import datetime
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


CHEMIN_APP = Path(__file__).resolve().parents[1] / "app.py"
CSV_IMPORTE = (
    "Date,Produit,Format,Quantite,Prix_unitaire_FCFA,Chiffre_affaires_FCFA\n"
    "2025-03-01,gingembre,33 cl,1,500,500\n"
).encode("utf-8")


def lancer_analyse() -> AppTest:
    page = AppTest.from_file(CHEMIN_APP, default_timeout=30).run()
    return page.button[0].click().run()


def lire_transactions(page: AppTest) -> str:
    valeurs = {metrique.label: metrique.value for metrique in page.metric}
    assert "Transactions" in valeurs, "L'analyse n'est plus affichée."
    return valeurs["Transactions"]


def test_page_de_demo_streamlit_s_execute_sans_erreur():
    page = AppTest.from_file(CHEMIN_APP, default_timeout=30).run()
    assert not page.exception

    page.button[0].click().run()

    assert not page.exception
    assert lire_transactions(page) == "40"


def test_filtre_produit_met_a_jour_l_analyse():
    page = lancer_analyse()

    page.sidebar.multiselect[0].set_value(["baobab"]).run()

    assert not page.exception
    # Nombre de lignes « baobab » dans data/ventes_test.csv.
    assert lire_transactions(page) == "13"


def test_filtre_format_met_a_jour_l_analyse():
    page = lancer_analyse()

    page.sidebar.multiselect[1].set_value(["1 L"]).run()

    assert not page.exception
    assert lire_transactions(page) == "13"


@pytest.mark.parametrize(
    ("periode", "attendu"),
    [
        ((datetime.date(2025, 1, 1), datetime.date(2025, 1, 2)), "6"),
        ((datetime.date(2025, 1, 1),), "3"),
        ((), "40"),
    ],
    ids=["periode complete", "date de debut seule", "periode effacee"],
)
def test_filtre_periode_met_a_jour_l_analyse(periode, attendu):
    page = lancer_analyse()

    page.sidebar.date_input[0].set_value(periode).run()

    assert not page.exception
    assert lire_transactions(page) == attendu


def test_nouveau_fichier_demande_une_nouvelle_analyse():
    page = lancer_analyse()

    page.file_uploader[0].set_value(("ventes.csv", CSV_IMPORTE, "text/csv")).run()

    assert not page.exception
    assert not page.metric

    page.button[0].click().run()

    assert lire_transactions(page) == "1"


@pytest.mark.parametrize(
    ("quantite", "attendu"),
    [("1200", "1 200"), ("1.5", "1,5")],
    ids=["entiere", "decimale"],
)
def test_quantite_affichee_sans_decimale_inutile(quantite, attendu):
    contenu = (
        "Date,Produit,Format,Quantite,Prix_unitaire_FCFA,Chiffre_affaires_FCFA\n"
        f"2025-03-01,gingembre,33 cl,{quantite},100,{float(quantite) * 100}\n"
    ).encode("utf-8")
    page = AppTest.from_file(CHEMIN_APP, default_timeout=30).run()
    page.file_uploader[0].set_value(("ventes.csv", contenu, "text/csv")).run()

    page.button[0].click().run()

    valeurs = {metrique.label: metrique.value for metrique in page.metric}
    assert valeurs["Quantité vendue"] == attendu
