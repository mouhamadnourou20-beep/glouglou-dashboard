# Glou Glou Dashboard

Tableau de bord Streamlit pour importer et analyser les ventes d'un petit commerce.

**[Essayer l'application en ligne](https://mouhamadnourou20-beep-glouglou-dashboard-app-qg9nkm.streamlit.app/)** : elle s'ouvre avec des ventes fictives.

![Tableau de bord Glou Glou : filtres, indicateurs et chiffre d'affaires par produit, avec des ventes fictives](docs/apercu.png)

## Installation sous Windows

Dans PowerShell, depuis le dossier du projet :

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

## Importer un fichier

Dans l'application, choisissez un fichier `.csv` ou `.xlsx` (10 Mo maximum). Pour Excel, l'application lit la feuille nommée « Ventes » ; si elle n'existe pas, elle lit la première feuille. Les fichiers restent en mémoire et ne sont pas enregistrés par le tableau de bord.

Les colonnes obligatoires sont :

`Date`, `Produit`, `Format`, `Quantite`, `Prix_unitaire_FCFA`, `Chiffre_affaires_FCFA`

L'import accepte les écritures courantes :

- **Colonnes :** accents, majuscules et variantes proches (`Quantité`, `Prix unitaire`, `Chiffre d'affaires`).
- **Montants :** `1 200`, `1200 FCFA`, `1 200,50`. Un montant ambigu comme `1,200` ou `1.200` est refusé.
- **Dates :** `01/02/2025` (jour/mois/année), `2025-02-01`, `1 février 2025`.
- **Total :** les lignes « TOTAL » en fin de fichier sont ignorées et signalées.

Les autres colonnes sont facultatives. `Remise_FCFA` est soustraite du produit quantité × prix ; si la colonne est absente ou la case vide, la remise vaut zéro. `Mode_paiement` permet d'afficher la répartition des paiements. Pour le bénéfice brut, `Cout_produits_FCFA` est utilisé directement s'il est complet ; sinon, `Cout_unitaire_FCFA` peut être multiplié par la quantité s'il est complet. Les coûts manquants ou invalides ne sont pas inventés.

Le rapport de validation signale les valeurs manquantes, les dates illisibles, les doublons, les quantités/prix non positifs et les chiffres d'affaires incohérents. Les anomalies doivent être vérifiées dans le fichier source ; l'application ne corrige ni ne supprime silencieusement les ventes.

Les recommandations sont des pistes descriptives à tester, affichées à partir de 30 transactions ; elles ne prédisent pas les ventes futures.

## Données de démonstration et confidentialité

`data/ventes_test.csv` contient 40 lignes entièrement fictives sur 14 jours. Il sert à la démonstration et ne correspond pas à des ventes réelles.

Pour les données confidentielles stockées localement, utilisez `data/prive/` : ce dossier est ignoré par Git. L'application ne sauvegarde pas les fichiers importés. Lancée sur votre ordinateur, elle n'envoie pas vos ventes en ligne. Dans la version hébergée, les fichiers importés passent par les serveurs de l'hébergeur (Streamlit Community Cloud) : n'y importez pas de données confidentielles.
