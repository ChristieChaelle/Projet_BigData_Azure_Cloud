
from __future__ import annotations
import streamlit as st
import requests
import math
from pathlib import Path
from dotenv import load_dotenv
import os
import re
import json
from streamlit.components.v1 import html as st_html

# Import de reconstruction  d'une figure Plotly à partir du HTML
try:
    import plotly.graph_objects as go
except Exception:  # pragma: no cover
    go = None  # type: ignore

# =====================================================
# CONFIGURATION PAGE (Toujours en première ligne)
# =====================================================
st.set_page_config(
    page_title="Analyse de Données Crédit",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# =====================================================
# VARIABLES D'ENVIRONNEMENT
# =====================================================
load_dotenv(Path(__file__).resolve().parents[2] / ".env")
API_BASE_URL = os.getenv("FLASK_API_URL")

# =====================================================
# STYLE CSS PROFESSIONNEL
# =====================================================
st.markdown(
    """
<style>
/* Page padding */
.block-container { padding-top: 1.2rem; padding-bottom: 2.5rem; }

/* Sidebar */
section[data-testid="stSidebar"] .stMarkdown { color: #1f2a44; }

.sidebar-card {
    background: white;
    border-radius: 14px;
    padding: 14px 14px 10px 14px;
    border: 1px solid rgba(31,42,68,0.08);
    box-shadow: 0 8px 20px rgba(31,42,68,0.05);
}
.sidebar-title { font-weight: 700; font-size: 14px; letter-spacing: .4px; color: #1f2a44; }
.sidebar-sub { font-size: 12px; color: rgba(31,42,68,0.70); margin-top: 4px; }

/* Top info bar */
.info-bar {
    background: linear-gradient(90deg, #1d4f91 0%, #2a6fbe 100%);
    border-radius: 14px;
    padding: 12px 14px;
    color: white;
    font-size: 13px;
    display: flex;
    align-items: center;
    justify-content: space-between;
}
.info-bar .pill {
    background: rgba(255,255,255,0.15);
    padding: 6px 10px;
    border-radius: 999px;
    font-size: 12px;
}

/* KPI strip */
.kpi-strip {
    background: #eef1fb;
    border-radius: 14px;
    padding: 14px;
    border: 1px solid rgba(31,42,68,0.06);
}
.kpi-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
.kpi {
    background: rgba(255,255,255,0.75);
    border: 1px solid rgba(31,42,68,0.06);
    border-radius: 12px;
    padding: 12px;
}
.kpi .v { font-weight: 800; font-size: 18px; color: #2a4a80; }
.kpi .l { font-size: 11px; color: rgba(31,42,68,0.70); margin-top: 2px; text-transform: uppercase; letter-spacing: .3px; }

/* Section cards */
.section-card {
    background: white;
    border-radius: 16px;
    padding: 16px;
    border: 1px solid rgba(31,42,68,0.08);
    box-shadow: 0 10px 26px rgba(31,42,68,0.06);
}
.section-title { font-weight: 800; font-size: 16px; color: #1f2a44; margin-bottom: 6px; }
.section-sub { font-size: 12px; color: rgba(31,42,68,0.70); margin-bottom: 10px; }

/* Recommendations */
.reco-wrap {
    background: #ecebff;
    border-radius: 16px;
    padding: 16px;
    border: 1px solid rgba(80, 70, 200, 0.12);
}
.reco-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.reco-col h4 { margin: 0 0 6px 0; font-size: 13px; color: #1f2a44; }
.reco-col ul { margin: 0; padding-left: 18px; color: rgba(31,42,68,0.85); font-size: 12px; }

/* Logo circulaire RB */
.rb-logo-circle {
    background-color: #1E4A8E;
    color: white;
    border-radius: 50%;
    width: 80px; height: 80px;
    display: flex; align-items: center; justify-content: center;
    font-weight: bold; font-size: 26px;
    margin: 0 auto 10px auto;
    box-shadow: 0 4px 10px rgba(0,0,0,0.2);
}
</style>
""",
    unsafe_allow_html=True,
)

# =====================================================
# PAGE ANALYSE
# =====================================================

# Les intitulés non confirmés sont conservés comme repères du frontend
# initial. Le titre de la figure retournée par Flask fait foi.
THEMES = {
    1: "Tranches d'âge",
    2: "Ratio crédit/revenu",
    3: "Demandes de crédit",
    4: "Contrat et propriété",
    5: "Famille et enfants",
    6: "Jour de demande",
    7: "Logement et stabilité",
    8: "Profil financier",
}
API_TIMEOUT = (10, 720)


def extract_plotly_figure_from_html(html):
    """Reconstitue la figure si possible ; sinon utilise le HTML original."""
    if go is None:
        return None
    decoder = json.JSONDecoder()
    # Recherche uniquement les appels de rendu, pas les définitions JS.
    pattern = r'Plotly\.newPlot\(\s*"[^"]+"\s*,\s*'
    for match in reversed(list(re.finditer(pattern, html))):
        try:
            data, end = decoder.raw_decode(html, match.end())
            rest = html[end:].lstrip()
            if not rest.startswith(",") or not isinstance(data, list):
                continue
            layout, _ = decoder.raw_decode(rest[1:].lstrip())
            if not isinstance(layout, dict):
                continue
            return go.Figure(data=data, layout=layout)
        except (ValueError, TypeError, KeyError):
            continue
    return None


def run_analysis(analysis_type, min_credit, max_credit, min_income):
    if not API_BASE_URL:
        raise RuntimeError("FLASK_API_URL non configurée.")
    values = (min_credit, max_credit, min_income)
    if not all(math.isfinite(v) and v >= 0 for v in values):
        raise RuntimeError("Les filtres doivent être positifs ou nuls et finis.")
    if min_credit > max_credit:
        raise RuntimeError("Le crédit minimum dépasse le crédit maximum.")
    try:
        response = requests.get(
            f"{API_BASE_URL.rstrip('/')}/get_dataviz",
            params={
                "analysis_type": analysis_type,
                "min_credit": min_credit,
                "max_credit": max_credit,
                "min_income": min_income
            },
            timeout=API_TIMEOUT
        )
    except requests.exceptions.Timeout as exc:
        raise RuntimeError("Délai dépassé pendant l'analyse Databricks.") from exc
    except requests.exceptions.RequestException as exc:
        raise RuntimeError("Impossible de joindre Flask.") from exc
    if response.status_code == 404:
        raise RuntimeError("Aucune donnée ne correspond aux filtres.")
    if response.status_code != 200:
        raise RuntimeError(f"Analyse indisponible (HTTP {response.status_code}).")
    if "text/html" not in response.headers.get("Content-Type", "").lower() or "Plotly.newPlot" not in response.text:
        raise RuntimeError("Le backend n'a pas retourné de graphique Plotly valide.")
    return response.text


def fmt_amount(value):
    return f"{value:,.0f}".replace(",", " ")


st.sidebar.markdown('<div class="rb-logo-circle">RB</div>', unsafe_allow_html=True)
st.sidebar.markdown("<h2 style='text-align:center; color:#1E4A8E;'>Risk Banking</h2>", unsafe_allow_html=True)
st.sidebar.markdown("---")

with st.sidebar.form("dataviz_form"):
    analysis_type = st.radio(
        "Thématique d'analyse",
        options=list(THEMES),
        format_func=lambda k: f"{k} - {THEMES[k]}",
        index=1
    )
    min_credit = st.number_input("Montant min. crédit", min_value=0.0, value=2500.0, step=500.0)
    max_credit = st.number_input("Montant max. crédit", min_value=0.0, value=1000000.0, step=500.0)
    min_income = st.number_input("Revenu annuel min.", min_value=0.0, value=16000.0, step=500.0)
    go_btn = st.form_submit_button("📊 Générer l'analyse", type="primary", use_container_width=True)

st.title("📊 Analyse de données crédit")
st.caption("Explorez les relations statistiques avec le risque de défaut. Les intitulés de la liste sont des repères ; le titre retourné par Databricks fait foi.")

RESULT_KEY = "rb_dataviz_result"
if go_btn:
    st.session_state.pop(RESULT_KEY, None)
    try:
        with st.spinner("Génération de l'analyse Databricks…"):
            raw_html = run_analysis(analysis_type, min_credit, max_credit, min_income)
        st.session_state[RESULT_KEY] = {
            "html": raw_html, "analysis_type": analysis_type,
            "min_credit": min_credit, "max_credit": max_credit,
            "min_income": min_income
        }
    except RuntimeError as exc:
        st.error(str(exc))

result = st.session_state.get(RESULT_KEY)
if result is None:
    st.info("Sélectionnez une thématique, appliquez les filtres et générez l'analyse.")
    st.stop()

st.subheader(f"Résultat de l'analyse n° {result['analysis_type']}")
st.caption("Filtres de la dernière analyse exécutée (montants dans l'unité du jeu de données).")
c1, c2, c3 = st.columns(3)
c1.metric("Crédit minimum", fmt_amount(result["min_credit"]))
c2.metric("Crédit maximum", fmt_amount(result["max_credit"]))
c3.metric("Revenu minimum", fmt_amount(result["min_income"]))

fig = extract_plotly_figure_from_html(result["html"])
if fig is not None:
    try:
        st.plotly_chart(fig, use_container_width=True)
    except Exception:
        st_html(result["html"], height=760, scrolling=True)
else:
    # Le HTML est produit par notre backend Flask local de confiance.
    st_html(result["html"], height=760, scrolling=True)

st.subheader("Indicateurs clés")
st.info(
    "La route actuelle retourne un graphique HTML, pas un jeu de KPI certifiés. "
    "Consultez les valeurs et effectifs disponibles dans les infobulles du graphique. "
    "Le total de clients et les moyennes globales ne sont pas estimés à partir des points."
)
with st.expander("Aide à l'interprétation"):
    st.write(
        "Comparer les taux entre groupes en tenant compte des effectifs. "
        "Une association statistique n'établit pas de causalité. "
        "Ces analyses sont pédagogiques et ne constituent pas une décision de crédit."
    )
