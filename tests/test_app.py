import pytest
from backend.app import app


# Configuration du client de test Flask
@pytest.fixture
def client():
    app.config["TESTING"] = True

    with app.test_client() as client:
        yield client


# Vérification de la disponibilité de l'API
def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "healthy"}
    
# Vérification de l'absence d'identifiant client
def test_prediction_missing_client_id(client):
    response = client.get("/predict_default")

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "Le paramètre client_id est requis."
    }


# Vérification d'un identifiant client invalide
def test_prediction_invalid_client_id(client):
    response = client.get("/predict_default?client_id=abc")

    assert response.status_code == 400
    assert response.get_json() == {
        "error": "L'identifiant du client doit être un entier."
    }
    
# Vérification des paramètres d'analyse invalides
@pytest.mark.parametrize("query", [
    "analysis_type=9",
    "analysis_type=abc",
    "min_credit=abc",
    "min_credit=-500",
    "min_credit=1000000&max_credit=2500"
])
def test_dataviz_invalid_parameters(client, query):
    response = client.get(f"/get_dataviz?{query}")

    assert response.status_code == 400
    assert "error" in response.get_json()
    
# Simulation d'une erreur de communication DataViz
def test_dataviz_technical_error(client, monkeypatch):

    def mock_dataviz(*args, **kwargs):
        return {
            "error": "Impossible de récupérer les données depuis Databricks."
        }

    monkeypatch.setattr(
        "backend.app.get_dataviz_from_databricks",
        mock_dataviz
    )

    response = client.get("/get_dataviz?analysis_type=1")

    assert response.status_code == 502
    assert "error" in response.get_json()
    
# Simulation d'une erreur de communication Prediction
def test_prediction_technical_error(client, monkeypatch):

    def mock_prediction(*args, **kwargs):
        return {
            "error": "Impossible de réaliser la prédiction depuis Databricks."
        }

    monkeypatch.setattr(
        "backend.app.predict_default_from_databricks",
        mock_prediction
    )

    response = client.get(
        "/predict_default?client_id=120194"
    )

    assert response.status_code == 502
    assert "error" in response.get_json()
    
# Vérification de la protection des informations techniques
def test_internal_server_error(client, monkeypatch):

    def mock_prediction(*args, **kwargs):
        raise RuntimeError("Information technique confidentielle")

    monkeypatch.setattr(
        "backend.app.predict_default_from_databricks",
        mock_prediction
    )

    response = client.get(
        "/predict_default?client_id=120194"
    )

    assert response.status_code == 500
    assert response.get_json() == {
        "error": "Une erreur interne est survenue."
    }
    
# Vérification d'une prédiction réussie
def test_prediction_success(client, monkeypatch):

    def mock_prediction(*args, **kwargs):
        return {
            "client_id": 120194,
            "client_info": {
                "gender": "M",
                "age": 25,
                "children_count": 0,
                "income": 450000.0,
                "credit_amount": 1237500.0,
                "income_type": "Working",
                "education_type": "Higher education",
                "family_status": "Single / not married",
                "housing_type": "House / apartment",
                "years_employed": 5.29
            },
            "prediction": {
                "risk_score": 0.31725536479242433,
                "predicted_default": 0
            }
        }

    monkeypatch.setattr(
        "backend.app.predict_default_from_databricks",
        mock_prediction
    )

    response = client.get(
        "/predict_default?client_id=120194"
    )

    data = response.get_json()

    assert response.status_code == 200
    assert data["client_id"] == 120194
    assert data["prediction"]["risk_score"] == pytest.approx(
        0.31725536479242433
    )
    assert data["prediction"]["predicted_default"] == 0
    assert data["client_info"]["gender"] == "Homme"
    assert data["client_info"]["years_employed"] == 5.3
    assert data["recommendation"]["risk_level"] == "Faible"
    assert "metadata" in data
    
# Vérification d'un client absent des données
def test_prediction_client_not_found(client, monkeypatch):

    def mock_prediction(*args, **kwargs):
        return {
            "error": "Client -1 introuvable.",
            "error_code": "CLIENT_NOT_FOUND",
            "client_id": -1
        }

    monkeypatch.setattr(
        "backend.app.predict_default_from_databricks",
        mock_prediction
    )

    response = client.get(
        "/predict_default?client_id=-1"
    )

    assert response.status_code == 404
    assert response.get_json() == {
        "error": "Client -1 introuvable.",
        "error_code": "CLIENT_NOT_FOUND",
        "client_id": -1
    }
    
# Vérification des scores de risque invalides
@pytest.mark.parametrize("risk_score", [
    -0.5,
    1.5,
    None,
    "abc",
    True
])
def test_prediction_invalid_score(client, monkeypatch, risk_score):

    def mock_prediction(*args, **kwargs):
        return {
            "client_id": 120194,
            "client_info": {
                "age": 25
            },
            "prediction": {
                "risk_score": risk_score,
                "predicted_default": 0
            }
        }

    monkeypatch.setattr(
        "backend.app.predict_default_from_databricks",
        mock_prediction
    )

    response = client.get(
        "/predict_default?client_id=120194"
    )

    assert response.status_code == 502
    assert "error" in response.get_json()
    
# Vérification de la génération d'un graphique
def test_dataviz_success(client, monkeypatch):

    def mock_dataviz(*args, **kwargs):
        return {
            "data": [
                {
                    "AGE_GROUP": "25-35 ans",
                    "DEFAULT_RATE": 10.66,
                    "CLIENT_COUNT": 72429
                },
                {
                    "AGE_GROUP": "35-45 ans",
                    "DEFAULT_RATE": 8.41,
                    "CLIENT_COUNT": 84261
                }
            ],
            "metadata": {
                "analysis_type": 1,
                "chart_type": "bar",
                "title": "Taux de défaut par tranche d'âge",
                "x_col": "AGE_GROUP",
                "y_col": "DEFAULT_RATE"
            }
        }

    monkeypatch.setattr(
        "backend.app.get_dataviz_from_databricks",
        mock_dataviz
    )

    response = client.get(
        "/get_dataviz?analysis_type=1&min_credit=2500"
    )

    assert response.status_code == 200
    assert response.mimetype == "text/html"
    assert b"Plotly.newPlot" in response.data
    
# Vérification d'une analyse sans résultats
def test_dataviz_empty_data(client, monkeypatch):

    def mock_dataviz(*args, **kwargs):
        return {
            "data": [],
            "metadata": {
                "analysis_type": 1,
                "chart_type": "bar",
                "title": "Taux de défaut par tranche d'âge",
                "x_col": "AGE_GROUP",
                "y_col": "DEFAULT_RATE"
            }
        }

    monkeypatch.setattr(
        "backend.app.get_dataviz_from_databricks",
        mock_dataviz
    )

    response = client.get(
        "/get_dataviz?analysis_type=1&min_credit=999999999"
    )

    assert response.status_code == 404
    assert "error" in response.get_json()
    
# Vérification d'une réponse Databricks incomplète
def test_dataviz_invalid_response(client, monkeypatch):

    def mock_dataviz(*args, **kwargs):
        return {}

    monkeypatch.setattr(
        "backend.app.get_dataviz_from_databricks",
        mock_dataviz
    )

    response = client.get("/get_dataviz?analysis_type=2")

    assert response.status_code == 502
    assert "error" in response.get_json()