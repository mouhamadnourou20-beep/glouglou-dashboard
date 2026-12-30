from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.analytics import (
    calculer_indicateurs,
    recommander,
    ventes_par_format,
    ventes_par_jour,
    ventes_par_mois,
    ventes_par_paiement,
    ventes_par_produit,
)
from src.data_loader import MAX_UPLOAD_SIZE_MB, charger_fichier
from src.validation import valider_ventes


CHEMIN_DEMO = Path(__file__).parent / "data" / "ventes_test.csv"


def _formater_fcfa(valeur: float) -> str:
    return f"{valeur:,.0f} FCFA".replace(",", " ")


def _formater_quantite(valeur: float) -> str:
    texte = f"{valeur:,.2f}".rstrip("0").rstrip(".")
    return texte.replace(",", " ").replace(".", ",")


def _colonnes_a_afficher(donnees: pd.DataFrame) -> pd.DataFrame:
    colonnes_internes = [
        colonne for colonne in donnees.columns if colonne.startswith("_")
    ]
    return donnees.drop(columns=colonnes_internes, errors="ignore")


def _afficher_graphiques(donnees: pd.DataFrame) -> None:
    par_produit = ventes_par_produit(donnees)
    st.plotly_chart(
        px.bar(
            par_produit,
            x="Chiffre_affaires_FCFA",
            y="Produit",
            orientation="h",
            title="Chiffre d'affaires par produit",
            labels={
                "Chiffre_affaires_FCFA": "Chiffre d'affaires (FCFA)",
                "Produit": "Produit",
            },
        ),
        width="stretch",
    )

    par_jour = ventes_par_jour(donnees)
    st.plotly_chart(
        px.bar(
            par_jour,
            x="Jour",
            y="Chiffre_affaires_FCFA",
            title="Ventes par jour de la semaine",
            labels={
                "Chiffre_affaires_FCFA": "Chiffre d'affaires (FCFA)",
                "Jour": "Jour",
            },
        ),
        width="stretch",
    )

    par_mois = ventes_par_mois(donnees)
    st.plotly_chart(
        px.line(
            par_mois,
            x="Mois",
            y="Chiffre_affaires_FCFA",
            markers=True,
            title="Évolution du chiffre d'affaires par mois",
            labels={
                "Chiffre_affaires_FCFA": "Chiffre d'affaires (FCFA)",
                "Mois": "Mois",
            },
        ),
        width="stretch",
    )

    paiement = ventes_par_paiement(donnees)
    if not paiement.empty:
        st.plotly_chart(
            px.pie(
                paiement,
                names="Mode_paiement",
                values="Chiffre_affaires_FCFA",
                title="Répartition par mode de paiement",
            ),
            width="stretch",
        )

    formats = ventes_par_format(donnees)
    st.plotly_chart(
        px.bar(
            formats,
            x="Format",
            y="Chiffre_affaires_FCFA",
            title="Chiffre d'affaires par format",
            labels={
                "Chiffre_affaires_FCFA": "Chiffre d'affaires (FCFA)",
                "Format": "Format",
            },
        ),
        width="stretch",
    )


def main() -> None:
    st.set_page_config(
        page_title="Glou Glou – Tableau de bord",
        page_icon="🥤",
        layout="wide",
    )
    st.title("Glou Glou – Tableau de bord")
    st.caption(
        "Importez un fichier Excel ou CSV : il reste en mémoire pendant "
        "votre session et n'est pas enregistré par l'application."
    )

    fichier = st.file_uploader(
        "Importer des ventes (.xlsx ou .csv)",
        type=["xlsx", "csv"],
        max_upload_size=MAX_UPLOAD_SIZE_MB,
        help=f"Taille maximale : {MAX_UPLOAD_SIZE_MB} Mo.",
    )

    if fichier is None:
        nom_fichier = CHEMIN_DEMO.name
        id_fichier = "demo"
        st.info("Aucun fichier importé : le jeu de démonstration fictif est utilisé.")
        donnees = pd.read_csv(CHEMIN_DEMO)
    else:
        nom_fichier = fichier.name
        id_fichier = fichier.file_id
        try:
            donnees = charger_fichier(fichier)
        except ValueError as erreur:
            st.error(str(erreur))
            st.stop()

    st.write(f"**Fichier :** {nom_fichier}")
    st.write(f"**Données chargées :** {len(donnees)} lignes")
    st.subheader("Aperçu des données")
    st.dataframe(donnees.head(20), width="stretch", hide_index=True)

    rapport = valider_ventes(donnees)
    st.subheader("Rapport de validation")
    if rapport.erreurs:
        for erreur in rapport.erreurs:
            st.error(erreur)
    if rapport.avertissements:
        for avertissement in rapport.avertissements:
            st.warning(avertissement)
    if not rapport.anomalies.empty:
        st.dataframe(rapport.anomalies, width="stretch", hide_index=True)
    if not rapport.est_valide:
        st.info("Corrigez les erreurs signalées, puis importez à nouveau le fichier.")
        st.stop()

    st.success("Les colonnes obligatoires et les données sont valides.")
    # Streamlit relance tout le script à chaque action : on mémorise le fichier
    # analysé pour que l'analyse reste affichée quand un filtre change.
    if st.button("Lancer l'analyse", type="primary"):
        st.session_state["fichier_analyse"] = id_fichier
    if st.session_state.get("fichier_analyse") != id_fichier:
        st.info("Consultez le rapport ci-dessus, puis lancez l'analyse.")
        st.stop()

    toutes_les_ventes = rapport.donnees_analyse
    debut = toutes_les_ventes["_date"].min().date()
    fin = toutes_les_ventes["_date"].max().date()

    st.sidebar.header("Filtres")
    periode = st.sidebar.date_input(
        "Période",
        value=(debut, fin),
        min_value=debut,
        max_value=fin,
    )
    produits = sorted(toutes_les_ventes["Produit"].astype(str).unique())
    formats = sorted(toutes_les_ventes["Format"].astype(str).unique())
    produits_choisis = st.sidebar.multiselect(
        "Produit", produits, default=produits
    )
    formats_choisis = st.sidebar.multiselect("Format", formats, default=formats)

    # Le calendrier renvoie 0, 1 ou 2 dates selon l'avancement de la sélection.
    if periode:
        debut_filtre, fin_filtre = periode[0], periode[-1]
    else:
        debut_filtre, fin_filtre = debut, fin

    masque = (
        toutes_les_ventes["_date"].dt.date.between(debut_filtre, fin_filtre)
        & toutes_les_ventes["Produit"].astype(str).isin(produits_choisis)
        & toutes_les_ventes["Format"].astype(str).isin(formats_choisis)
    )
    selection = toutes_les_ventes.loc[masque].copy()

    st.subheader("Indicateurs de la sélection")
    indicateurs = calculer_indicateurs(selection)
    # Deux colonnes : avec trois, les gros montants étaient coupés.
    haut = st.columns(2)
    bas = st.columns(2)
    haut[0].metric(
        "Chiffre d'affaires", _formater_fcfa(indicateurs["chiffre_affaires"])
    )
    bas[0].metric("Transactions", f"{indicateurs['transactions']:,}".replace(",", " "))
    bas[1].metric("Quantité vendue", _formater_quantite(indicateurs["quantite"]))
    if rapport.benefice_disponible and indicateurs["benefice_brut"] is not None:
        haut[1].metric(
            "Bénéfice brut estimé",
            _formater_fcfa(indicateurs["benefice_brut"]),
        )
    else:
        st.caption(
            "Bénéfice brut non calculé : le fichier ne contient pas de coûts "
            "totaux ou unitaires complets."
        )

    st.subheader("Analyses des ventes")
    if selection.empty:
        st.info("Aucune vente ne correspond aux filtres sélectionnés.")
    else:
        _afficher_graphiques(selection)

    st.subheader("Ventes filtrées")
    ventes_visibles = _colonnes_a_afficher(selection)
    st.dataframe(ventes_visibles, width="stretch", hide_index=True)
    st.download_button(
        "Télécharger la sélection en CSV",
        data=ventes_visibles.to_csv(index=False).encode("utf-8-sig"),
        file_name="ventes_filtrees.csv",
        mime="text/csv",
    )

    st.subheader("Pistes commerciales à tester")
    pistes = recommander(selection)
    for piste in pistes:
        st.write(f"- {piste}")


if __name__ == "__main__":
    main()
