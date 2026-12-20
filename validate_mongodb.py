
# =====================================================
# CLOUD_BD - RISK BANKING
# VALIDATION DES DONNEES MONGODB
# =====================================================

import os
import csv

from pathlib import Path
from dotenv import load_dotenv
from pymongo import MongoClient


# =====================================================
# 1. CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

MONGODB_URI = os.getenv("MONGODB_URI")

CSV_PATH = BASE_DIR / "data" / "mongodb_clients_source.csv"

DB_NAME = "default_risk"
COLLECTION_NAME = "users_data"


# =====================================================
# 2. CHARGEMENT DES DONNEES SOURCES
# =====================================================

source_clients = {}

with open(
    CSV_PATH,
    encoding="utf-8-sig",
    newline=""
) as file:

    reader = csv.DictReader(file)

    for row in reader:

        client_id = int(row["SK_CURR_ID"])

        if client_id in source_clients:
            raise ValueError(f"Doublon CSV : {client_id}")

        source_clients[client_id] = {
            "AMT_INCOME_TOTAL": float(row["AMT_INCOME_TOTAL"]),
            "DAYS_EMPLOYED": int(row["DAYS_EMPLOYED"])
        }


# =====================================================
# 3. RECUPERATION DES DOCUMENTS MONGODB
# =====================================================

if not MONGODB_URI:
    raise ValueError("MONGODB_URI non configuree")

with MongoClient(
    MONGODB_URI,
    serverSelectionTimeoutMS=10000
) as client:

    collection = client[DB_NAME][COLLECTION_NAME]

    documents = list(collection.find({}, {"_id": 0}))

    indexes = collection.index_information()


# =====================================================
# 4. COMPARAISON DES IDENTIFIANTS
# =====================================================

mongo_clients = {
    doc["SK_CURR_ID"]: doc
    for doc in documents
    if "SK_CURR_ID" in doc
}

source_ids = set(source_clients)
mongo_ids = set(mongo_clients)

missing_ids = source_ids - mongo_ids
extra_ids = mongo_ids - source_ids

duplicate_ids = (
    sum("SK_CURR_ID" in doc for doc in documents)
    - len(mongo_clients)
)


# =====================================================
# 5. COMPARAISON DES DONNEES FINANCIERES
# =====================================================

income_errors = []
employment_errors = []
invalid_profiles = []

required_fields = {
    "SK_CURR_ID",
    "FirstName",
    "LastName",
    "PhotoURL",
    "AMT_INCOME_TOTAL",
    "DAYS_EMPLOYED",
    "is_synthetic_profile"
}

for doc in documents:

    if (
        not required_fields.issubset(doc)
        or doc.get("is_synthetic_profile") is not True
        or type(doc.get("SK_CURR_ID")) is not int
        or not all(
            isinstance(doc.get(field), str)
            and doc[field].strip()
            for field in ("FirstName", "LastName", "PhotoURL")
        )
    ):
        invalid_profiles.append(doc.get("SK_CURR_ID"))

for client_id in source_ids & mongo_ids:

    source = source_clients[client_id]
    mongo = mongo_clients[client_id]

    if mongo.get("AMT_INCOME_TOTAL") != source["AMT_INCOME_TOTAL"]:
        income_errors.append(client_id)

    if mongo.get("DAYS_EMPLOYED") != source["DAYS_EMPLOYED"]:
        employment_errors.append(client_id)


# =====================================================
# 6. VERIFICATION DE L'INDEX UNIQUE
# =====================================================

unique_index = any(
    index.get("unique") is True
    and index.get("key") == [("SK_CURR_ID", 1)]
    for index in indexes.values()
)


# =====================================================
# 7. RESULTATS
# =====================================================

print("========================================")
print("RISK BANKING - VALIDATION MONGODB")
print("========================================")

print("Clients CSV :", len(source_clients))
print("Documents MongoDB :", len(documents))
print("Identifiants uniques :", len(mongo_ids))

print("\n--- INTEGRITE DES DONNEES ---")

print("Identifiants manquants :", len(missing_ids))
print("Identifiants supplementaires :", len(extra_ids))
print("Identifiants en double :", duplicate_ids)

print("Erreurs de revenus :", len(income_errors))
print("Erreurs d'anciennete :", len(employment_errors))
print("Profils invalides :", len(invalid_profiles))

print("Index unique :", unique_index)

print("\n--- VALEURS PARTICULIERES ---")

special_employment = sum(
    doc.get("DAYS_EMPLOYED") == 365243
    for doc in documents
)

print("Anciennetes 365243 :", special_employment)

print("\n--- CONCLUSION ---")

if (
    len(source_clients) == 1000
    and len(documents) == 1000
    and len(mongo_ids) == 1000
    and not missing_ids
    and not extra_ids
    and duplicate_ids == 0
    and not income_errors
    and not employment_errors
    and not invalid_profiles
    and unique_index
    and special_employment == 174
):

    print("VALIDATION COMPLETE : OK")

else:

    print("VALIDATION COMPLETE : ECHEC")
    raise SystemExit(1)
