# =====================================================
# RISK BANKING - PAGE D'ACCUEIL
# =====================================================
# Présentation de l'application de scoring bancaire.
# Navigation vers les modules de prédiction et d'analyse.
# Vérification de la disponibilité du backend Flask.
# Présentation de l'architecture technique du projet.
# =====================================================

import streamlit as st
import requests
import os
from dotenv import load_dotenv

st.set_page_config(
    page_title="Accueil",
    page_icon="🏦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =====================================================
# VARIABLES D'ENVIRONNEMENT
# =====================================================

load_dotenv()

API_BASE_URL = os.getenv(
    "FLASK_API_URL",
    "http://127.0.0.1:5000"
).rstrip("/")

# =====================================================
# VÉRIFICATION DE LA DISPONIBILITÉ DU BACKEND
# =====================================================

def check_api_health() -> bool:
    """Vérifie si le backend Flask est disponible."""

    try:
        response = requests.get(
            f"{API_BASE_URL}/health",
            timeout=3
        )

        return (
            response.status_code == 200
            and response.json().get("status") == "healthy"
        )

    except (requests.RequestException, ValueError):
        return False
    
# =====================================================
# 3️⃣ STYLE CSS PROFESSIONNEL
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
# IDENTITÉ VISUELLE - BARRE LATÉRALE
# =====================================================

st.sidebar.markdown(
    '<div class="rb-logo-circle">RB</div>',
    unsafe_allow_html=True
)

st.sidebar.markdown(
    "<h2 style='text-align:center; color:#1E4A8E; margin-top:0;'>"
    "Risk Banking</h2>",
    unsafe_allow_html=True
)

# =====================================================
# ÉTAT DU BACKEND
# =====================================================

st.sidebar.divider()

st.sidebar.subheader("État du système")

if check_api_health():
    st.sidebar.success("API Flask disponible")
else:
    st.sidebar.error("API Flask indisponible")

st.sidebar.caption("Databricks Serverless")

st.sidebar.button("Actualiser l'état")

# =====================================================
# PRÉSENTATION DE L'APPLICATION
# =====================================================

st.title("🏦 Risk Banking")

st.subheader("Assistant intelligent de scoring bancaire")

st.info(
    "💡 Bienvenue dans notre application d'analyse "
    "du risque de crédit."
)

st.markdown("""
Cette application permet d'accompagner les conseillers
bancaires dans l'analyse des profils clients et
l'évaluation du risque de défaut de paiement.

Elle s'appuie sur le Big Data, le Machine Learning
et les technologies Cloud.
""")

# =====================================================
# MODULES DE L'APPLICATION
# =====================================================

st.divider()

st.subheader("Fonctionnalités principales")

col1, col2 = st.columns(2)

with col1:
    with st.container(border=True):
        st.subheader("👤 Prédiction client")

        st.write(
            "Consulter le profil d'un client et évaluer "
            "son score de risque de défaut de paiement."
        )

        st.page_link(
            "pages/1_client_prediction.py",
            label="Accéder aux prédictions",
            icon="📝"
        )

with col2:
    with st.container(border=True):
        st.subheader("📊 Analyse de données")

        st.write(
            "Explorer les données bancaires à travers "
            "huit analyses graphiques interactives."
        )

        st.page_link(
            "pages/2_data_analysis.py",
            label="Accéder aux analyses",
            icon="📈"
        )

# =====================================================
# ARCHITECTURE TECHNIQUE
# =====================================================

st.divider()

st.subheader("Architecture technique")

st.write(
    "L'application repose sur une architecture "
    "combinant plusieurs technologies complémentaires."
)

tech1, tech2, tech3, tech4 = st.columns(4)

with tech1:
    with st.container(border=True):
        st.markdown("### 🖥️ Streamlit")
        st.caption("Frontend")
        st.write("Interface utilisateur interactive.")

with tech2:
    with st.container(border=True):
        st.markdown("### ⚙️ Flask")
        st.caption("Backend")
        st.write("API REST et traitement des requêtes.")

with tech3:
    with st.container(border=True):
        st.markdown("### ☁️ Databricks")
        st.caption("Big Data & Machine Learning")
        st.write("Analyses et prédictions Serverless.")

with tech4:
    with st.container(border=True):
        st.markdown("### 🗄️ MongoDB")
        st.caption("Stockage des données")
        st.write("Historisation des résultats.")
        st.caption("Intégration à venir")