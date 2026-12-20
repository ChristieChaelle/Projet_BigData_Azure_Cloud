import streamlit as st
import requests
import os
import pymongo
import math
from pathlib import Path
from dotenv import load_dotenv

# =====================================================
# CONFIGURATION PAGE (Toujours en première ligne)
# =====================================================
st.set_page_config(
    page_title="Prédiction client",
    page_icon="📝",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =====================================================
# VARIABLES D'ENVIRONNEMENT
# =====================================================
load_dotenv(Path(__file__).resolve().parents[2] / ".env")
MONGODB_URI = os.getenv("MONGODB_URI")
FLASK_API_URL = os.getenv("FLASK_API_URL")

# =====================================================
# STYLE CSS PROFESSIONNEL
# =====================================================
st.markdown("""
<style>
:root { --rb-blue: #1E4A8E; }

/* Logo circulaire RB */
.rb-logo-circle {
    background-color: var(--rb-blue);
    color: white;
    border-radius: 50%;
    width: 80px; height: 80px;
    display: flex; align-items: center; justify-content: center;
    font-weight: bold; font-size: 26px;
    margin: 0 auto 10px auto;
    box-shadow: 0 4px 10px rgba(0,0,0,0.2);
}

.rb-card {
    background: white;
    padding: 25px;
    border-radius: 15px;
    box-shadow: 0 4px 15px rgba(0,0,0,0.05);
    margin-bottom: 20px;
}

/* Section Actions Recommandées */
.action-item {
    background-color: #f8f9fa;
    border-left: 5px solid var(--rb-blue);
    padding: 12px 18px;
    margin-bottom: 10px;
    border-radius: 0 10px 10px 0;
    font-size: 0.95em;
    color: #333;
}

.metric-label { color: #6c757d; font-size: 0.9em; margin-bottom: 2px; }
.metric-value { font-weight: bold; font-size: 1.1em; color: var(--rb-blue); }

/* Couleur de la barre de progression */
.stProgress > div > div > div > div { background-color: var(--rb-blue); }
</style>
""", unsafe_allow_html=True)

# =====================================================
# DONNEES CLIENTS ET API
# =====================================================
API_TIMEOUT = (10, 720)
AVATAR_URL = "https://www.w3schools.com/howto/img_avatar.png"


def get_client_personal_data(client_id):
    """Lit le profil MongoDB sans exposer les paramètres de connexion."""
    if not MONGODB_URI:
        raise RuntimeError("MONGODB_URI non configurée.")
    try:
        with pymongo.MongoClient(
            MONGODB_URI, serverSelectionTimeoutMS=10000,
            connectTimeoutMS=10000, socketTimeoutMS=15000
        ) as mongo:
            return mongo["default_risk"]["users_data"].find_one(
                {"SK_CURR_ID": client_id}, {"_id": 0}
            )
    except pymongo.errors.PyMongoError as exc:
        raise RuntimeError("MongoDB indisponible. Vérifiez la connexion.") from exc


def predict_default_risk(client_id):
    """Récupère la réponse complète de Flask (sans recalculer la catégorie)."""
    if not FLASK_API_URL:
        raise RuntimeError("FLASK_API_URL non configurée.")
    try:
        response = requests.get(
            f"{FLASK_API_URL.rstrip('/')}/predict_default",
            params={"client_id": client_id},
            timeout=API_TIMEOUT
        )
    except requests.exceptions.Timeout as exc:
        raise RuntimeError("Délai dépassé lors de la prédiction.") from exc
    except requests.exceptions.RequestException as exc:
        raise RuntimeError("Impossible de joindre Flask.") from exc

    if response.status_code == 404:
        raise RuntimeError("Client introuvable dans les données Databricks.")
    if response.status_code != 200:
        raise RuntimeError(f"Prédiction indisponible (HTTP {response.status_code}).")
    try:
        data = response.json()
        score = data["prediction"]["risk_score"]
        recommendation = data["recommendation"]
        if (
            data["client_id"] != client_id
            or isinstance(score, bool)
            or not isinstance(score, (int, float))
            or not math.isfinite(score)
            or not 0 <= score <= 1
            or not isinstance(data["client_info"], dict)
            or not isinstance(recommendation["risk_level"], str)
            or not isinstance(recommendation["decision"], str)
            or not isinstance(recommendation.get("action_plan", []), list)
        ):
            raise ValueError("Réponse incohérente")
    except (ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("Réponse de prédiction invalide.") from exc
    return data


def format_anciennete(days):
    """Conserve les valeurs sources, mais affiche une durée lisible."""
    if isinstance(days, bool) or not isinstance(days, (int, float)):
        return "Non renseignée"
    if not math.isfinite(days) or days > 0:
        return "Non renseignée"
    return f"{abs(days) / 365.25:.1f} ans".replace(".", ",")


def format_montant(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return "Non renseigné"
    if not math.isfinite(value):
        return "Non renseigné"
    return f"{value:,.2f}".replace(",", " ").replace(".", ",")


# =====================================================
# INTERFACE STREAMLIT
# =====================================================
st.sidebar.markdown('<div class="rb-logo-circle">RB</div>', unsafe_allow_html=True)
st.sidebar.markdown("<h2 style='text-align:center; color:#1E4A8E;'>Risk Banking</h2>", unsafe_allow_html=True)
st.sidebar.markdown("---")

with st.sidebar.form("prediction_form"):
    client_input = st.text_input("Saisir l'ID client", placeholder="Ex : 120194")
    analyze_btn = st.form_submit_button("🚀 Analyser le risque", type="primary", use_container_width=True)

with st.sidebar.expander("❓ Aide"):
    st.write("MongoDB fournit le profil de démonstration ; Flask et Databricks exécutent la prédiction.")

RESULT_KEY = "rb_prediction_result"
if analyze_btn:
    # Effacer le dossier précédent avant toute nouvelle demande.
    st.session_state.pop(RESULT_KEY, None)
    try:
        client_id = int(client_input.strip())
        if client_id <= 0:
            raise ValueError
    except ValueError:
        st.error("Saisissez un identifiant client entier positif.")
    else:
        try:
            with st.spinner("⏳ Recherche du profil et calcul du score…"):
                profile = get_client_personal_data(client_id)
                if profile is None:
                    raise RuntimeError("Client absent de MongoDB.")
                prediction = predict_default_risk(client_id)
            st.session_state[RESULT_KEY] = {
                "profile": profile, "prediction": prediction
            }
        except RuntimeError as exc:
            st.error(str(exc))

result = st.session_state.get(RESULT_KEY)
if result is None:
    st.info("💡 Saisissez un identifiant client dans la barre latérale.")
    st.stop()

profile = result["profile"]
data = result["prediction"]
info = data["client_info"]
prediction = data["prediction"]
recommendation = data["recommendation"]
metadata = data.get("metadata") or {}

st.title(f"🔮 Dossier : {profile.get('FirstName', '')} {profile.get('LastName', '')}")
st.caption(f"Identifiant client : {data['client_id']}")
if profile.get("is_synthetic_profile") is True:
    st.info("Identité fictive générée par Faker pour la démonstration. Les données financières proviennent de Databricks.")

_, avatar_col, _ = st.columns([3, 1, 3])
with avatar_col:
    st.image(profile.get("PhotoURL") or AVATAR_URL, width=120)

st.warning(metadata.get("disclaimer") or "Score non calibré et recommandation pédagogique. Ne constitue pas une décision réelle de crédit.")

# Les onglets n'ont pas besoin de relancer le Job ML.
analysis_tab, profile_tab = st.tabs(["📊 Analyse du risque", "👤 Profil client"])
with analysis_tab:
    score = prediction["risk_score"]
    category = recommendation["risk_level"]
    st.subheader("Score de risque")
    c1, c2 = st.columns([3, 1])
    c1.progress(float(score))
    c2.metric("Score du modèle", f"{score:.1%}")
    st.markdown(f"**Catégorie :** {category}")
    st.markdown(f"**Recommandation pédagogique :** {recommendation['decision']}")
    if recommendation.get("explanation"):
        st.write(recommendation["explanation"])
    if recommendation.get("alternative"):
        st.write(recommendation["alternative"])
    st.caption(f"Classe prédite : {prediction.get('predicted_default', 'Non disponible')}")
    st.subheader("Actions recommandées")
    for action in recommendation.get("action_plan", []):
        st.write(f"• {action}")
    if not recommendation.get("action_plan"):
        st.info("Aucune action spécifique retournée.")
    if metadata:
        with st.expander("Informations sur la prédiction"):
            for label, key in [
                ("Modèle", "model_type"), ("Exécution", "execution_mode"),
                ("Date", "analysis_date"), ("Heure", "analysis_time"),
                ("Version", "version"), ("Source", "data_source")
            ]:
                if metadata.get(key):
                    st.write(f"**{label} :** {metadata[key]}")

with profile_tab:
    st.subheader("Informations financières")
    c1, c2, c3 = st.columns(3)
    c1.metric("Revenu annuel", format_montant(profile.get("AMT_INCOME_TOTAL")))
    c2.metric("Ancienneté professionnelle", format_anciennete(profile.get("DAYS_EMPLOYED")))
    c3.metric("Montant du crédit", format_montant(info.get("credit_amount")))
    st.caption("Montants dans l'unité du jeu de données source (devise non confirmée).")
    st.subheader("Informations du dossier")
    fields = [
        ("Âge", "age"), ("Nombre d'enfants", "children_count"),
        ("Type de revenu", "income_type"), ("Niveau d'études", "education_type"),
        ("Situation familiale", "family_status"), ("Logement", "housing_type"),
    ]
    for label, key in fields:
        value = info.get(key)
        st.write(f"**{label} :** {value if value is not None else 'Non renseigné'}")
    st.subheader("Facteurs d'influence")
    st.info("Le backend actuel ne fournit pas d'explications individuelles du modèle. Aucun facteur d'influence chiffré n'est inventé.")
