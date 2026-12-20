# CLOUD_BD - Risk Banking

Analyse du risque de défaut de paiement et démonstration de prédictions individuelles. L'application associe un traitement distribué sur Databricks Serverless, une API Flask, une base MongoDB Atlas et une interface Streamlit.

> Le score du modèle n'est pas calibré. Les recommandations sont pédagogiques et ne constituent pas une décision réelle de crédit. Les noms et prénoms MongoDB sont fictifs et ne permettent pas d'identifier les personnes du jeu de données.

## 1. Fonctionnalités

- Prédiction du risque de défaut pour un identifiant client existant.
- Consultation d'un profil client de démonstration avec les données financières sources et une identité synthétique.
- Huit types d'analyse statistique, filtres de crédit et de revenu, graphiques interactifs Plotly.
- Exécution à la demande des Jobs Databricks via la Jobs API 2.2.
- Validation des paramètres, gestion des erreurs, journalisation et cache des analyses graphiques.
- Scripts reproductibles d'alimentation et de contrôle d'intégrité MongoDB.
- Tests automatisés des routes Flask.

## 2. Architecture technique

```mermaid
flowchart TD
    U["Utilisateur"] --> S["Streamlit"]
    S --> M["MongoDB Atlas"]
    S --> F["API REST Flask"]
    F --> J["Databricks Jobs API 2.2"]
    J --> D["CLOUD_BD_DataViz"]
    J --> P["CLOUD_BD_Prediction"]
    D --> V["Unity Catalog : donnees"]
    P --> V
    P --> ML["Modeles Spark ML"]
    V -. "Export CSV" .-> G["Python + Faker"]
    G --> M
```

| Composant | Responsabilité |
|---|---|
| Streamlit | Interface multipage : accueil, prédiction individuelle et analyse globale |
| Flask | API REST, orchestration des Jobs, validation et formatage des réponses |
| Databricks Serverless | Calculs distribués, statistiques et inférence ML |
| Unity Catalog | Stockage des données et des modèles Spark |
| MongoDB Atlas | Documents clients consultés par identifiant |
| Faker | Génération d'identités synthétiques reproductibles |
| Plotly | Visualisation des résultats agrégés |

La prédiction ne repose pas sur les noms ou les prénoms générés par Faker. Le modèle utilise les données de crédit disponibles dans Databricks.

## 3. Organisation du dépôt

```text
CLOUD_BD/
├── backend/
│   └── app.py
├── frontend/
│   ├── accueil.py
│   └── pages/
│       ├── 1_client_prediction.py
│       └── 2_data_analysis.py
├── model/
│   ├── DataViz_Serverless.ipynb
│   ├── Integration_Databricks_SOLUTIONS.ipynb
│   ├── ML_SOLUTIONS.ipynb
│   ├── Prediction_Serverless.ipynb
│   ├── TP1_EDA_SOLUTIONS.ipynb
│   └── TP2_ML_SOLUTIONS.ipynb
├── data/                          # Données locales, non versionnées
├── scripts/
│   └── test_mongodb_connection.py
├── tests/
│   └── test_app.py
├── .streamlit/
│   └── config.toml
├── .env.example
├── .gitignore
├── populate_mongodb.py
├── validate_mongodb.py
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

## 4. Prérequis et installation locale

Environnement utilisé pour les validations : Windows, PowerShell et Python 3.13.14. Un workspace Databricks avec accès Serverless et un cluster MongoDB Atlas accessibles sont nécessaires aux fonctionnalités réelles.

Depuis la racine du dépôt :

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Pour exécuter les tests automatisés et mesurer leur couverture, installer aussi les dépendances de développement :

```powershell
python -m pip install -r requirements-dev.txt
python -m pip check
```

### Variables d'environnement

Créer une configuration locale à partir du modèle si elle n'existe pas encore :

```powershell
Copy-Item .env.example .env
```

Renseigner les variables dans le fichier local, sans communiquer leurs valeurs confidentielles :

| Variable | Description |
|---|---|
| DATABRICKS_INSTANCE | URL HTTPS du workspace Databricks |
| DATABRICKS_TOKEN | Jeton d'accès autorisé pour les Jobs |
| DATAVIZ_JOB_ID | Identifiant du Job d'analyse |
| ML_JOB_ID | Identifiant du Job de prédiction |
| MONGODB_URI | URI de connexion MongoDB Atlas |
| FLASK_API_URL | URL locale du backend, par exemple http://127.0.0.1:5000 |
| CONNECTION_STRING | Chaîne de monitoring Azure, facultative |

En l'absence de monitoring Azure, une journalisation locale est utilisée. Autoriser l'adresse IP de développement dans MongoDB Atlas et utiliser un compte ayant les droits nécessaires sur la collection du projet.

Ne pas publier le fichier .env, les secrets Streamlit, les jetons ou les données sources. Les notebooks doivent également être nettoyés de leurs secrets, y compris les sorties qui pourraient en contenir. Révoquer tout jeton déjà exposé.

## 5. Configuration Databricks

### Ressources Unity Catalog

Les chemins utilisés par la configuration validée sont :

```text
/Volumes/workspace/cloud_bd/data/application_train.csv
/Volumes/workspace/cloud_bd/data/test.csv
/Volumes/workspace/cloud_bd/models/preprocessor.spark
/Volumes/workspace/cloud_bd/models/model.spark
```

Les données ne sont pas incluses dans le dépôt. Se procurer les jeux de données Home Credit autorisés à l'usage dans le projet et les déposer aux emplacements attendus. Le fichier test.csv employé dans ce projet correspond à un sous-ensemble de 1 000 enregistrements ; il ne s'agit pas nécessairement du fichier de test officiel du jeu de données.

L'entraînement utilise les données disponibles dans application_train.csv. Le préprocesseur et le modèle de régression logistique Spark sont sauvegardés dans le volume de modèles. Si ces ressources ne sont plus disponibles, reprendre le notebook TP2_ML_SOLUTIONS pour les reconstruire avant de lancer les prédictions.

### Jobs Serverless

Importer les notebooks nécessaires dans le workspace, puis configurer deux Jobs à une tâche chacun et renseigner leurs identifiants dans .env.

| Job | Notebook | Tâche |
|---|---|---|
| CLOUD_BD_DataViz | DataViz_Serverless | dataviz_task |
| CLOUD_BD_Prediction | Prediction_Serverless | prediction_task |

Paramètres de DataViz : analysis_type, min_credit, max_credit, min_income. Paramètre de prédiction : client_id.

Le backend déclenche le Job, suit son état, récupère le résultat JSON de la tâche terminée, puis construit une réponse HTTP. Le Job doit conserver le contrat de sortie attendu par Flask. Le notebook Integration_Databricks_SOLUTIONS permet de tester indépendamment cette communication.

## 6. Initialisation MongoDB

La base utilisée est **default_risk**, collection **users_data**. Les identifiants Databricks sont associés au champ unique SK_CURR_ID.

### 6.1. Export des données sources

Dans un notebook Databricks Python, produire un CSV contenant uniquement les trois champs nécessaires à la reconstruction des profils :

```python
source = "/Volumes/workspace/cloud_bd/data/test.csv"
destination = "/Volumes/workspace/cloud_bd/data/mongodb_clients_source.csv"

df = spark.read.option("header", True).option("inferSchema", True).csv(source)
export = (
    df.select("SK_ID_CURR", "AMT_INCOME_TOTAL", "DAYS_EMPLOYED")
      .withColumnRenamed("SK_ID_CURR", "SK_CURR_ID")
      .orderBy("SK_CURR_ID")
)
export.toPandas().to_csv(destination, index=False, encoding="utf-8")
```

Cette exportation Pandas est adaptée au petit sous-ensemble de 1 000 lignes utilisé ici. Télécharger le CSV depuis le volume Unity Catalog et le placer à l'emplacement local data/mongodb_clients_source.csv.

### 6.2. Génération et insertion des profils

Tester d'abord la génération sans écrire dans MongoDB :

```powershell
python .\populate_mongodb.py
```

Si le résultat est conforme, exécuter l'alimentation :

```powershell
python .\populate_mongodb.py --apply
```

Le script valide les données sources, génère les noms et prénoms avec Faker fr_FR en utilisant l'identifiant comme graine, puis crée un index unique et effectue des upserts groupés. Les valeurs financières brutes sont conservées.

Attention : le mode --apply écrit dans MongoDB et peut actualiser les champs d'un profil déjà présent. Utiliser uniquement la collection de démonstration prévue pour ce projet.

### 6.3. Vérification des données

```powershell
python .\validate_mongodb.py
```

Le contrôle réalisé dans l'environnement du projet a confirmé :

| Indicateur | Résultat |
|---|---:|
| Clients sources | 1 000 |
| Documents MongoDB | 1 000 |
| Identifiants uniques | 1 000 |
| Identifiants manquants ou supplémentaires | 0 |
| Doublons | 0 |
| Erreurs de revenus ou d'ancienneté | 0 |
| Profils invalides selon le script | 0 |
| Index unique | Actif |
| Anciennetés codées 365243 | 174 |

Le champ is_synthetic_profile indique que l'identité est fictive. Les données financières et l'identifiant proviennent du jeu de données source. L'interface affiche la valeur particulière 365243 comme ancienneté non renseignée plutôt que comme une durée réelle.

## 7. Backend Flask

Le backend assure la communication entre Streamlit et Databricks Serverless. Il valide les paramètres, orchestre les exécutions, formate les prédictions et crée des graphiques Plotly. Les analyses graphiques réussies bénéficient d'un cache en mémoire (10 minutes pour la route DataViz).

### Routes API

| Route | Méthode | Description |
|---|---|---|
| /health | GET | Vérification de la disponibilité du backend Flask |
| /get_dataviz | GET | Génération d'une analyse graphique au format HTML |
| /predict_default | GET | Prédiction individuelle au format JSON |
| /feedback | POST | Enregistrement des retours utilisateurs dans les logs |

Exemples de requêtes locales, après démarrage du serveur :

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:5000/health"
Invoke-RestMethod -Uri "http://127.0.0.1:5000/predict_default?client_id=120194"
```

La route health confirme la disponibilité HTTP de Flask, pas celle des services distants. La route de prédiction peut lancer un calcul Serverless ; le temps de réponse dépend du Job et son utilisation peut être facturée.

## 8. Lancement de l'application

Ouvrir deux terminaux PowerShell dans la racine du dépôt et activer l'environnement virtuel dans chacun si nécessaire.

Terminal 1 — backend :

```powershell
python .\backend\app.py
```

Le serveur écoute sur http://127.0.0.1:5000.

Terminal 2 — frontend :

```powershell
python -m streamlit run .\frontend\accueil.py
```

Ouvrir http://localhost:8501.

### Exemple de démonstration

Dans la page Prédiction client, saisir l'identifiant puis cliquer sur Analyser le risque. Le résultat reste disponible pendant la consultation des onglets d'analyse et de profil dans la session Streamlit.

| Identifiant | Nom fictif (Faker 40.83.0) | Score observé | Classe prédite |
|---|---|---:|---:|
| 120194 | Tristan Ferrand | 31,73 % | 0 |
| 119759 | Jérôme Aubert | 17,32 % | 0 |

Les chiffres correspondent à la version testée du modèle. La classe 0 ne garantit pas l'absence de défaut. Les catégories faibles, moyennes et élevées utilisent les seuils pédagogiques du backend de 40 % et 70 %.

Dans la page Analyse de données, sélectionner une thématique, renseigner les filtres et générer l'analyse. Le titre du graphique retourné par Databricks fait foi. Les intitulés de certaines thématiques du menu restent à harmoniser. Les KPI globaux ne sont pas reconstitués à partir des seuls points du graphique.

## 9. Tests et résultats

### Tests automatisés

Les tests utilisent Pytest et simulent les réponses de Databricks pour valider les routes Flask sans exécuter les Jobs cloud.

```powershell
python -m pytest .\tests\test_app.py -v
```

Mesure de couverture :

```powershell
python -m pytest .\tests\test_app.py --cov=backend.app --cov-report=term-missing
```

| Indicateur | Résultat de référence |
|---|---:|
| Tests exécutés | 21 |
| Tests réussis | 21 |
| Tests échoués | 0 |
| Taux de réussite | 100 % |
| Durée du dernier passage communiqué | 17,34 s |
| Couverture rapportée dans le README précédent | 52 % |

La couverture de 52 % est une mesure historique, non recalculée lors de la finalisation de ce document. Ces tests couvrent notamment les paramètres invalides, les réponses incomplètes, les erreurs internes et la génération de graphiques.

### Tests réels du backend

Une série de cinq vérifications a été exécutée le 20 décembre 2026 :

| Scénario | Résultat observé |
|---|---|
| GET /health | Statut healthy |
| Prédiction 120194 | HTTP 200, score de 31,73 % |
| Prédiction 119759 | HTTP 200, score de 17,32 % |
| Client absent (-1) | HTTP 404, CLIENT_NOT_FOUND |
| Analyse DataViz | HTTP 200, HTML contenant un graphique Plotly |

Le contrôle d'intégrité MongoDB est également réussi. Les captures de l'application ont confirmé l'affichage du dossier client 119759 et d'un graphique DataViz. Le README initial mentionnait des tests manuels des huit analyses ; une harmonisation complète des libellés des thématiques n'a pas été vérifiée lors de cette finalisation.

## 10. Limites et perspectives

- Application locale de démonstration, non conçue pour la production bancaire.
- Cache en mémoire et serveur Flask local ; aucun déploiement distribué du frontend/backend n'est requis pour la démonstration.
- Score non calibré : le pourcentage ne doit pas être interprété comme une probabilité validée de défaut.
- Recommandations indicatives, sans décision automatique d'octroi de crédit.
- Absence d'explications individuelles chiffrées du modèle dans le contrat API actuel.
- Unité monétaire du jeu de données non confirmée.
- Les identités Faker sont fictives ; elles ne reconstituent pas l'identité réelle des clients.
- Les données et modèles résidant dans Unity Catalog et les accès MongoDB restent nécessaires à une exécution réelle.
- Temps d'exécution variable des Jobs Serverless ; les tests automatisés ne remplacent pas les tests d'intégration cloud.

Perspectives possibles : exposer des KPI agrégés fiables sous forme JSON, harmoniser les huit thématiques, ajouter une méthode d'explicabilité du modèle et étendre les tests aux traitements distants.
