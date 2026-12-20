# =====================================================
# 1. IMPORTATION DES BIBLIOTHÈQUES
# =====================================================
# Bibliothèques nécessaires à l'API Flask, aux appels
# Databricks, à la visualisation des données et
# à la journalisation.
from flask import Flask, jsonify, request, Response
import requests
import json
import time
import pandas as pd
import plotly.express as px
import os
from dotenv import load_dotenv
from flask_caching import Cache
from functools import wraps
from datetime import datetime
from typing import Dict, Any, Optional, Union
#from opencensus.ext.azure.log_exporter import AzureLogHandler
import logging


# Charger les variables d'environnement
load_dotenv()

app = Flask(__name__)

# Configuration du cache
cache_config = {
    "DEBUG": True,
    "CACHE_TYPE": "SimpleCache",
    "CACHE_DEFAULT_TIMEOUT": 900  # 15 minutes
}
app.config.from_mapping(cache_config)
cache = Cache(app)

# =====================================================
# VARIABLES D'ENVIRONNEMENT
# =====================================================
# Paramètres de connexion à Databricks
DATABRICKS_HOST = os.getenv("DATABRICKS_INSTANCE")
DATABRICKS_TOKEN = os.getenv("DATABRICKS_TOKEN")

# Identifiants des Jobs Databricks Serverless
DATAVIZ_JOB_ID = os.getenv("DATAVIZ_JOB_ID")
ML_JOB_ID = os.getenv("ML_JOB_ID")

# Configuration du monitoring Azure
CONNECTION_STRING = os.getenv("CONNECTION_STRING")


# =====================================================
# CONFIGURATION DES ROUTES
# =====================================================

# Création de la route pour la vérification de l'état de l'API
@app.route('/health', methods=['GET'])
def health_check():
    """
    Vérifie que le backend Flask est opérationnel.
    """

    return jsonify({"status": "healthy"}), 200

# =====================================================
# JOURNALISATION ET MONITORING
# =====================================================

# Initialisation du logger
logger = logging.getLogger("simple_logger")
logger.setLevel(logging.INFO)
logger.propagate = False

# Configuration de la journalisation locale
if not logger.handlers:
    console_handler = logging.StreamHandler()

    formatter = logging.Formatter(
        "%(asctime)s - %(levelname)s - %(message)s"
    )

    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # Activation facultative du monitoring Azure
    if CONNECTION_STRING:
        try:
            from opencensus.ext.azure.log_exporter import AzureLogHandler

            logger.addHandler(
                AzureLogHandler(
                    connection_string=CONNECTION_STRING
                )
            )

            logger.info("Monitoring Azure configuré.")

        except Exception as e:
            logger.warning(
                "Monitoring Azure indisponible : %s",
                type(e).__name__
            )

    else:
        logger.info("Journalisation locale activée.")

# =====================================================
# FONCTIONS UTILITAIRES
# =====================================================

def databricks_request(
    method: str,
    endpoint: str,
    params: Optional[Dict[str, Any]] = None,
    payload: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Exécute une requête HTTP vers l'API Databricks et retourne le résultat au format JSON.
    """

    # Vérification des paramètres de connexion
    if not DATABRICKS_HOST or not DATABRICKS_TOKEN:
        raise RuntimeError(
            "Les paramètres de connexion Databricks ne sont pas renseignés."
        )

    # Construction de l'URL
    url = (
        f"{DATABRICKS_HOST.rstrip('/')}/"
        f"{endpoint.lstrip('/')}"
    )

    # Authentification
    headers = {
        "Authorization": f"Bearer {DATABRICKS_TOKEN}",
        "Content-Type": "application/json"
    }

    try:
        # Exécution de la requête HTTP
        response = requests.request(
            method=method,
            url=url,
            headers=headers,
            params=params,
            json=payload,
            timeout=30
        )

        # Vérification du statut HTTP
        response.raise_for_status()

        return response.json()

    except requests.exceptions.RequestException as e:
        logger.error(
            "Erreur API Databricks : %s",
            type(e).__name__
        )

        raise RuntimeError(
            "Erreur lors de la communication "
            "avec l'API Databricks."
        ) from e

# Déclenchement d'un Job Databricks
def run_databricks_job(
    job_id: Union[int, str],
    parameters: Optional[Dict[str, str]] = None
) -> int:
    """
    Déclenche un Job Databricks Serverless et retourne son identifiant d'exécution.
    """

    # Vérification de l'identifiant du Job
    if not job_id:
        raise ValueError("Identifiant du Job non renseigné.")

    # Construction des paramètres de la requête
    payload = {
        "job_id": int(job_id)
    }

    # Ajout des paramètres du notebook
    if parameters is not None:
        payload["notebook_params"] = parameters

    # Déclenchement du Job
    response = databricks_request(
        method="POST",
        endpoint="/api/2.2/jobs/run-now",
        payload=payload
    )

    # Récupération de l'identifiant d'exécution
    run_id = response.get("run_id")

    if run_id is None:
        raise RuntimeError(
            "Identifiant d'exécution non retourné."
        )

    # Journalisation
    logger.info(
        "Job Databricks déclenché : %s - Run ID : %s",
        job_id,
        run_id
    )

    return run_id

# Suivi de l'exécution d'un Job Databricks
def wait_for_job(
    run_id: int,
    timeout: int = 600,
    poll_interval: int = 5
) -> Dict[str, Any]:
    """
    Attend la fin de l'exécution d'un Job Databricks
    et retourne les informations de son exécution.
    """

    # Initialisation du suivi
    start_time = time.monotonic()
    previous_state = None

    while time.monotonic() - start_time < timeout:

        # Récupération de l'état du Job
        run_info = databricks_request(
            method="GET",
            endpoint="/api/2.2/jobs/runs/get",
            params={"run_id": run_id}
        )

        state = run_info.get("state", {})
        life_cycle_state = state.get("life_cycle_state")
        result_state = state.get("result_state")

        # Journalisation des changements d'état
        if life_cycle_state != previous_state:
            logger.info(
                "Run %s - État du Job : %s",
                run_id,
                life_cycle_state
            )
            previous_state = life_cycle_state

        # Vérification de la fin du Job
        if life_cycle_state in (
            "TERMINATED",
            "SKIPPED",
            "INTERNAL_ERROR"
        ):
            if result_state == "SUCCESS":
                logger.info(
                    "Run %s - Job terminé avec succès.",
                    run_id
                )
                return run_info

            logger.error(
                "Run %s - Échec du Job : %s",
                run_id,
                result_state
            )

            raise RuntimeError(
                f"Échec du Job Databricks : {result_state}."
            )

        # Attente avant la prochaine vérification
        time.sleep(poll_interval)

    # Gestion du dépassement du délai d'attente
    logger.error(
        "Run %s - Délai d'attente dépassé.",
        run_id
    )

    raise TimeoutError(
        f"Le Job Databricks a dépassé le délai "
        f"d'attente de {timeout} secondes."
    )

# 5.4. Récupération du résultat d'un Job Databricks
def get_job_output(
    run_info: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Récupère le résultat JSON produit par le notebook exécuté dans un Job Databricks.
    """

    # Récupération des tâches du Job
    tasks = run_info.get("tasks", [])

    # Vérification de la structure du Job
    if len(tasks) != 1:
        raise RuntimeError(
            "Le Job doit contenir une seule tâche."
        )

    # Récupération de l'identifiant de la tâche
    task_run_id = tasks[0].get("run_id")

    if task_run_id is None:
        raise RuntimeError(
            "Identifiant d'exécution de la tâche introuvable."
        )

    # Récupération du résultat du notebook
    response = databricks_request(
        method="GET",
        endpoint="/api/2.2/jobs/runs/get-output",
        params={"run_id": task_run_id}
    )

    notebook_output = response.get("notebook_output", {})

    # Vérification de l'intégrité du résultat
    if notebook_output.get("truncated", False):
        raise RuntimeError(
            "Le résultat du notebook est tronqué."
        )

    result_json = notebook_output.get("result")

    if not isinstance(result_json, str) or not result_json:
        raise RuntimeError(
            "Aucun résultat retourné par le notebook."
        )

    # Conversion du résultat JSON en dictionnaire Python
    try:
        result = json.loads(result_json)

    except json.JSONDecodeError as e:
        logger.error(
            "Task Run %s - Résultat JSON invalide.",
            task_run_id
        )

        raise RuntimeError(
            "Le résultat du notebook n'est pas un JSON valide."
        ) from e

    # Vérification du format du résultat
    if not isinstance(result, dict):
        raise RuntimeError(
            "Le résultat doit être un dictionnaire."
        )

    logger.info(
        "Task Run %s - Résultat JSON récupéré avec succès.",
        task_run_id
    )

    return result

# =====================================================
# EXÉCUTION DES ANALYSES DE DONNÉES
# =====================================================

def get_dataviz_from_databricks(
    analysis_type: int,
    min_credit: Optional[float] = None,
    max_credit: Optional[float] = None,
    min_income: Optional[float] = None
) -> Dict[str, Any]:
    """
    Exécute le Job DataViz sur Databricks Serverless
    et retourne les résultats de l'analyse.
    """

    try:
        # Préparation des paramètres du notebook
        parameters = {
            "analysis_type": str(analysis_type),
            "min_credit": (
                str(min_credit) if min_credit is not None else ""
            ),
            "max_credit": (
                str(max_credit) if max_credit is not None else ""
            ),
            "min_income": (
                str(min_income) if min_income is not None else ""
            )
        }

        # Déclenchement du Job DataViz
        run_id = run_databricks_job(
            DATAVIZ_JOB_ID,
            parameters
        )

        # Attente de la fin de l'exécution
        run_info = wait_for_job(run_id)

        # Récupération des résultats
        result = get_job_output(run_info)

        return result

    except (RuntimeError, TimeoutError, ValueError) as e:
        logger.error(
            "Échec de l'analyse DataViz : %s",
            type(e).__name__
        )

        # Retour d'un message d'erreur sans informations sensibles
        return {
            "error": "Impossible de récupérer les données depuis Databricks."
        }

def api_error_handler(f):
    """
    Décorateur pour gérer uniformément les erreurs dans les endpoints API.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        try:
            return f(*args, **kwargs)

        except Exception as e:
            # Journalisation du type d'erreur sans données sensibles
            logger.error(
                f"Erreur dans l'API {f.__name__}: {type(e).__name__}"
            )

            # Retour d'un message générique à l'utilisateur
            return jsonify({
                "error": "Une erreur interne est survenue."
            }), 500

    return decorated_function

# =====================================================
# PRÉDICTION DU RISQUE DE DÉFAUT
# =====================================================

def predict_default_from_databricks(
    client_id: int
) -> Dict[str, Any]:
    """
    Exécute le Job de prédiction sur Databricks Serverless
    et retourne les informations du client et son score
    de risque de défaut.
    """

    try:
        # Préparation des paramètres du notebook
        parameters = {
            "client_id": str(client_id)
        }

        # Déclenchement du Job de prédiction
        run_id = run_databricks_job(
            ML_JOB_ID,
            parameters
        )

        # Attente de la fin de l'exécution
        run_info = wait_for_job(run_id)

        # Récupération du résultat de la prédiction
        result = get_job_output(run_info)

        return result

    except (RuntimeError, TimeoutError, ValueError) as e:
        logger.error(
            "Échec de la prédiction Databricks : %s",
            type(e).__name__
        )

        # Retour d'un message d'erreur sans informations sensibles
        return {
            "error": "Impossible de réaliser la prédiction depuis Databricks."
        }

# =========== Routes API ===========

# GESTION DES FEEDBACKS UTILISATEURS
@app.route('/feedback', methods=['POST'])
def log_message():
    """
    Reçoit les retours des utilisateurs et les transmet
    au système de journalisation.
    """

    # Récupération du contenu JSON
    data = request.get_json(silent=True)

    # Vérification du format des données
    if not isinstance(data, dict):
        return jsonify({
            "error": "Un objet JSON valide est requis."
        }), 400

    # Récupération des informations du feedback
    message = data.get("message", "Message vide")
    custom_dimensions = data.get("custom_dimensions", {})
    is_positive = data.get("is_positive", True)

    # Validation des paramètres
    if (
        not isinstance(message, str)
        or not isinstance(custom_dimensions, dict)
        or not isinstance(is_positive, bool)
    ):
        return jsonify({
            "error": "Format du feedback invalide."
        }), 400

    # Journalisation du feedback
    if is_positive:
        logger.info(
            "Feedback positif : %s",
            message,
            extra={"custom_dimensions": custom_dimensions}
        )
    else:
        logger.warning(
            "Feedback négatif : %s",
            message,
            extra={"custom_dimensions": custom_dimensions}
        )

    # Confirmation de la prise en compte du feedback
    return jsonify({
        "success": True,
        "logged": message
    }), 200

# ROUTE DE VISUALISATION DES DONNÉES
@app.route('/get_dataviz', methods=['GET'])
@cache.cached(
    timeout=600,
    query_string=True,
    response_filter=lambda response: (
        isinstance(response, Response)
        and response.status_code == 200
    )
)
@api_error_handler
def get_dataviz():
    """
    Exécute une analyse statistique sur Databricks
    Serverless et retourne un graphique Plotly en HTML.
    """

    # Récupération et conversion des paramètres
    try:
        analysis_type = int(
            request.args.get("analysis_type", "2")
        )

        min_credit = request.args.get("min_credit", "")
        max_credit = request.args.get("max_credit", "")
        min_income = request.args.get("min_income", "")

        min_credit = float(min_credit) if min_credit else None
        max_credit = float(max_credit) if max_credit else None
        min_income = float(min_income) if min_income else None

    except ValueError:
        return jsonify({
            "error": "Les paramètres doivent être numériques."
        }), 400

    # Validation du type d'analyse
    if analysis_type not in range(1, 9):
        return jsonify({
            "error": "Le type d'analyse doit être compris entre 1 et 8."
        }), 400

    # Validation des filtres
    for value in (min_credit, max_credit, min_income):
        if value is not None and not (
            0 <= value < float("inf")
        ):
            return jsonify({
                "error": "Les filtres doivent être positifs ou nuls et finis."
            }), 400

    if (
        min_credit is not None
        and max_credit is not None
        and min_credit > max_credit
    ):
        return jsonify({
            "error": "Le crédit minimum dépasse le crédit maximum."
        }), 400

    # Exécution de l'analyse sur Databricks
    analysis_result = get_dataviz_from_databricks(
        analysis_type=analysis_type,
        min_credit=min_credit,
        max_credit=max_credit,
        min_income=min_income
    )

    # Vérification des erreurs Databricks
    if "error" in analysis_result:
        return jsonify(analysis_result), 502

    # Vérification de la structure du résultat
    if (
        "data" not in analysis_result
        or "metadata" not in analysis_result
    ):
        return jsonify({
            "error": "Résultat Databricks incomplet."
        }), 502

    # Conversion des résultats en DataFrame pandas
    df = pd.DataFrame(analysis_result["data"])

    if df.empty:
        return jsonify({
            "error": "Aucune donnée ne correspond aux filtres."
        }), 404

    # Récupération des métadonnées
    metadata = analysis_result["metadata"]

    # Création du graphique Plotly
    fig = create_plotly_figure(df, metadata)

    # Conversion du graphique en HTML
    html_content = fig.to_html(
        include_plotlyjs=True,
        full_html=True
    )

    # Retour du graphique vers Streamlit
    return Response(
        html_content,
        mimetype="text/html"
    )

# ROUTE DE PRÉDICTION DU RISQUE DE DÉFAUT
@app.route('/predict_default', methods=['GET'])
@api_error_handler
def predict_default():
    """
    Exécute une prédiction sur Databricks Serverless
    et retourne les informations du client au format JSON.
    """

    # Récupération et validation de l'identifiant
    client_id = request.args.get("client_id")

    if not client_id:
        return jsonify({
            "error": "Le paramètre client_id est requis."
        }), 400

    try:
        client_id = int(client_id)

    except ValueError:
        return jsonify({
            "error": "L'identifiant du client doit être un entier."
        }), 400

    # Exécution de la prédiction sur Databricks
    prediction_result = predict_default_from_databricks(
        client_id=client_id
    )

    # Vérification du format du résultat
    if not isinstance(prediction_result, dict):
        return jsonify({
            "error": "Format de réponse Databricks invalide."
        }), 502

    # Gestion des erreurs Databricks
    if "error" in prediction_result:

        if prediction_result.get("error_code") == "CLIENT_NOT_FOUND":
            return jsonify(prediction_result), 404

        return jsonify(prediction_result), 502

    # Vérification de la structure du résultat
    if (
        "client_info" not in prediction_result
        or "prediction" not in prediction_result
        or prediction_result.get("client_id") != client_id
    ):
        return jsonify({
            "error": "Résultat de prédiction incomplet ou incohérent."
        }), 502

    # Récupération et validation du score de risque
    risk_score = prediction_result["prediction"].get("risk_score")

    if (
        not isinstance(risk_score, (int, float))
        or isinstance(risk_score, bool)
        or not 0 <= risk_score <= 1
    ):
        return jsonify({
            "error": "Score de risque invalide."
        }), 502

    # Formatage des informations du client
    prediction_result["client_info"] = format_client_data(
        prediction_result["client_info"]
    )

    # Recommandation à titre pédagogique
    prediction_result["recommendation"] = get_recommendation(
        risk_score
    )

    # Ajout des métadonnées de la prédiction
    now = datetime.now()

    prediction_result["metadata"] = {
        "analysis_date": now.strftime("%d/%m/%Y"),
        "analysis_time": now.strftime("%H:%M"),
        "version": "1.2.3",
        "model_type": "Régression logistique",
        "data_source": "Home Credit Default Risk - test.csv",
        "execution_mode": "Databricks Serverless",
        "disclaimer": (
            "Score non calibré et recommandation pédagogique. "
            "Ne constitue pas une décision réelle de crédit."
        )
    }

    # Retour du résultat vers Streamlit
    response = jsonify(prediction_result)
    response.headers["Cache-Control"] = "no-store"

    return response, 200

# INTERPRÉTATION DU SCORE DE RISQUE
def get_recommendation(risk_score):
    """
    Génère une recommandation pédagogique en fonction
    du score de risque retourné par le modèle.

    Les seuils utilisés sont indicatifs et ne constituent
    pas des critères réels d'octroi de crédit.
    """

    # Niveau de risque élevé
    if risk_score >= 0.70:
        return {
            "decision": "Analyse approfondie recommandée",
            "explanation": (
                "Le modèle attribue un score de risque élevé."
            ),
            "alternative": (
                "Soumettre le dossier à une analyse humaine."
            ),
            "risk_level": "Élevé",
            "action_plan": [
                "Vérifier les informations du dossier",
                "Examiner les facteurs associés au score",
                "Évaluer les limites de la prédiction"
            ]
        }

    # Niveau de risque moyen
    elif risk_score >= 0.40:
        return {
            "decision": "Analyse complémentaire recommandée",
            "explanation": (
                "Le modèle attribue un score de risque intermédiaire."
            ),
            "alternative": (
                "Compléter l'analyse avec des informations vérifiées."
            ),
            "risk_level": "Moyen",
            "action_plan": [
                "Vérifier la cohérence des données",
                "Approfondir l'analyse du dossier",
                "Faire examiner le résultat par un analyste"
            ]
        }

    # Niveau de risque faible
    else:
        return {
            "decision": "Score de risque faible",
            "explanation": (
                "Le modèle attribue un score relativement faible, "
                "sans garantir l'absence de défaut."
            ),
            "alternative": (
                "Poursuivre l'analyse habituelle du dossier."
            ),
            "risk_level": "Faible",
            "action_plan": [
                "Vérifier les informations du client",
                "Examiner les autres indicateurs financiers",
                "Tenir compte des limites du modèle"
            ]
        }

# FORMATAGE DES INFORMATIONS DU CLIENT
def format_client_data(client_info):
    """
    Formate les informations du client retournées
    par Databricks pour leur affichage dans Streamlit.
    """

    # Copie des données pour préserver le résultat original
    formatted_info = client_info.copy()

    # Formatage de l'âge
    if isinstance(formatted_info.get("age"), (int, float)):
        formatted_info["age"] = int(formatted_info["age"])

    # Formatage de l'ancienneté professionnelle
    years_employed = formatted_info.get("years_employed")

    if isinstance(years_employed, (int, float)):
        if 0 <= years_employed <= 100:
            formatted_info["years_employed"] = round(
                years_employed, 1
            )
        else:
            formatted_info["years_employed"] = None

    # Formatage des montants financiers
    for field in ["income", "credit_amount"]:
        if formatted_info.get(field) is not None:
            formatted_info[field] = round(
                float(formatted_info[field])
            )

    # Dictionnaire de traduction des informations
    translations = {
        "gender": {
            "M": "Homme",
            "F": "Femme"
        },
        "income_type": {
            "Working": "Salarié",
            "Commercial associate": "Commercial",
            "Pensioner": "Retraité",
            "State servant": "Fonctionnaire",
            "Entrepreneur": "Entrepreneur"
        },
        "education_type": {
            "Higher education": "Enseignement supérieur",
            "Secondary / secondary special": "Secondaire",
            "Incomplete higher": "Supérieur incomplet",
            "Lower secondary": "Premier cycle secondaire",
            "Academic degree": "Diplôme universitaire"
        },
        "family_status": {
            "Married": "Marié(e)",
            "Single / not married": "Célibataire",
            "Civil marriage": "Pacs",
            "Separated": "Séparé(e)",
            "Widow": "Veuf/veuve"
        },
        "housing_type": {
            "House / apartment": "Maison / appartement",
            "Rented apartment": "Location",
            "With parents": "Chez les parents",
            "Municipal apartment": "Logement social",
            "Office apartment": "Logement de fonction",
            "Co-op apartment": "Coopérative"
        }
    }

    # Application des traductions
    for field, translation_dict in translations.items():
        if field in formatted_info:
            formatted_info[field] = translation_dict.get(
                formatted_info[field],
                formatted_info[field]
            )

    return formatted_info

# GÉNÉRATION DES GRAPHIQUES PLOTLY
def create_plotly_figure(df, metadata):
    """
    Génère un graphique Plotly à partir des données
    agrégées et des métadonnées retournées par Databricks.
    """

    chart_type = metadata["chart_type"]
    title = metadata["title"]

    # Ordre logique des catégories
    category_orders = {
        "AGE_GROUP": [
            "< 25 ans",
            "25-35 ans",
            "35-45 ans",
            "45-55 ans",
            "55 ans et plus"
        ],
        "EMPLOYMENT_LENGTH": [
            "< 1 an", "1-3 ans", "3-5 ans",
            "5-10 ans", "10 ans et plus"
        ],
        "ENQUIRY_GROUP": [
            "Aucune demande",
            "1-2 demandes",
            "3-5 demandes",
            "6-10 demandes",
            "> 10 demandes"
        ],
        "WEEKDAY_APPR_PROCESS_START": [
            "MONDAY", "TUESDAY", "WEDNESDAY",
            "THURSDAY", "FRIDAY", "SATURDAY", "SUNDAY"
        ]
    }

    # Sélection des informations disponibles pour les infobulles
    hover_data = [
        column for column in [
            "CLIENT_COUNT",
            "COUNT",
            "APPLICATION_COUNT",
            "AVG_CREDIT",
            "AVG_INCOME",
            "NAME_INCOME_TYPE"
        ]
        if column in df.columns
    ]

    # Diagramme en barres
    if chart_type == "bar":

        x_col = metadata["x_col"]
        y_col = metadata["y_col"]

        fig = px.bar(
            df,
            x=x_col,
            y=y_col,
            color="CLIENT_COUNT",
            title=title,
            labels={
                x_col: x_col.replace("_", " "),
                y_col: "Taux de défaut (%)",
                "CLIENT_COUNT": "Nombre de clients"
            },
            category_orders=category_orders,
            hover_data=hover_data,
            color_continuous_scale=px.colors.sequential.Viridis
        )

    # Nuage de points
    elif chart_type == "scatter":

        x_col = metadata["x_col"]
        y_col = metadata["y_col"]

        if "COUNT" in df.columns:
            size_col = "COUNT"
        elif "CLIENT_COUNT" in df.columns:
            size_col = "CLIENT_COUNT"
        else:
            size_col = None

        fig = px.scatter(
            df,
            x=x_col,
            y=y_col,
            size=size_col,
            color=y_col,
            title=title,
            labels={
                "AVG_RATIO": "Ratio crédit/revenu moyen",
                "AVG_INCOME": "Revenu moyen",
                "DEFAULT_RATE": "Taux de défaut (%)",
                "NAME_INCOME_TYPE": "Type de revenu",
                "CLIENT_COUNT": "Nombre de clients",
                "COUNT": "Nombre de clients"
            },
            hover_data=hover_data,
            color_continuous_scale=px.colors.sequential.Plasma
        )

        fig.update_traces(mode="markers")

    # Diagramme en barres groupées
    elif chart_type == "bar_grouped":

        x_col = metadata["x_col"]
        y_col = metadata["y_col"]
        group_col = metadata["group_col"]

        fig = px.bar(
            df,
            x=x_col,
            y=y_col,
            color=group_col,
            barmode="group",
            title=title,
            labels={
                x_col: x_col.replace("_", " "),
                y_col: "Taux de défaut (%)",
                group_col: "Propriété immobilière"
            },
            hover_data=hover_data,
            color_discrete_sequence=px.colors.qualitative.Set1
        )

        fig.update_traces(
            texttemplate="%{y:.2f}%",
            textposition="outside"
        )

    # Carte thermique
    elif chart_type == "heatmap":

        x_col = metadata["x_col"]
        y_col = metadata["y_col"]
        z_col = metadata["z_col"]

        # Construction de la matrice des taux de défaut
        heatmap_data = df.pivot(
            index=y_col,
            columns=x_col,
            values=z_col
        ).sort_index()

        fig = px.imshow(
            heatmap_data,
            title=title,
            aspect="auto",
            text_auto=".2f",
            color_continuous_scale=px.colors.sequential.Plasma,
            labels={
                "x": x_col.replace("_", " "),
                "y": y_col.replace("_", " "),
                "color": "Taux de défaut (%)"
            }
        )

        # Afficher les pourcentages uniquement pour les cellules renseignées.
        fig.update_traces(
            text=heatmap_data.map(
                lambda value: f"{value:.2f}%" if pd.notna(value) else ""
            ).to_numpy(),
            texttemplate="%{text}"
)

    # Graphique polaire
    elif chart_type == "polar":

        theta_col = metadata["theta_col"]
        r_col = metadata["r_col"]

        fig = px.line_polar(
            df,
            r=r_col,
            theta=theta_col,
            line_close=True,
            title=title,
            category_orders=category_orders,
            hover_data=hover_data,
            color_discrete_sequence=["red"]
        )

        fig.update_traces(fill="toself")

        fig.update_layout(
            polar=dict(
                radialaxis=dict(
                    rangemode="tozero",
                    ticksuffix="%"
                )
            )
        )

    # Type de graphique non reconnu
    else:
        raise ValueError(
            f"Type de graphique non reconnu : {chart_type}"
        )

    # Mise en page commune aux graphiques
    fig.update_layout(
        title={
            "text": title,
            "x": 0.5,
            "xanchor": "center"
        },
        template="plotly_white",
        height=700
    )

    return fig

if __name__ == "__main__":

    # Démarrage du serveur en environnement local
    # Démarrage du serveur en environnement local
    app.run(
        debug=False,
        host="127.0.0.1",
        port=5000
    )