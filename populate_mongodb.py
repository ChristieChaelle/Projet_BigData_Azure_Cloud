
# =====================================================
# CLOUD_BD - RISK BANKING
# ALIMENTATION DE MONGODB AVEC FAKER
# =====================================================

import os
import csv
import math
import argparse

from pathlib import Path
from dotenv import load_dotenv
from faker import Faker
from pymongo import MongoClient, UpdateOne


# =====================================================
# 1. CONFIGURATION
# =====================================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

MONGODB_URI = os.getenv("MONGODB_URI")

CSV_PATH = BASE_DIR / "data" / "mongodb_clients_source.csv"

DB_NAME = "default_risk"
COLLECTION_NAME = "users_data"

EXPECTED_CLIENTS = 1000

AVATAR_URL = "https://www.w3schools.com/howto/img_avatar.png"

fake = Faker("fr_FR")


# =====================================================
# 2. CHARGEMENT ET VALIDATION DES DONNEES
# =====================================================

def load_clients():

    if not CSV_PATH.is_file():
        raise FileNotFoundError(
            f"Fichier introuvable : {CSV_PATH}"
        )

    clients = []
    seen_ids = set()

    required_columns = {
        "SK_CURR_ID",
        "AMT_INCOME_TOTAL",
        "DAYS_EMPLOYED"
    }

    with open(
        CSV_PATH,
        mode="r",
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)

        if not required_columns.issubset(
            reader.fieldnames or []
        ):
            raise ValueError(
                "Colonnes obligatoires manquantes."
            )

        for line_number, row in enumerate(reader, start=2):

            client_id = int(row["SK_CURR_ID"])
            income = float(row["AMT_INCOME_TOTAL"])
            days_employed = int(row["DAYS_EMPLOYED"])

            if client_id <= 0:
                raise ValueError(
                    f"Identifiant invalide, ligne {line_number}"
                )

            if client_id in seen_ids:
                raise ValueError(
                    f"Identifiant en double : {client_id}"
                )

            if not math.isfinite(income) or income < 0:
                raise ValueError(
                    f"Revenu invalide : {client_id}"
                )

            seen_ids.add(client_id)

            clients.append({
                "SK_CURR_ID": client_id,
                "AMT_INCOME_TOTAL": income,
                "DAYS_EMPLOYED": days_employed
            })

    if len(clients) != EXPECTED_CLIENTS:
        raise ValueError(
            f"{EXPECTED_CLIENTS} clients attendus, "
            f"{len(clients)} trouves."
        )

    return clients


# =====================================================
# 3. GENERATION DES PROFILS FICTIFS
# =====================================================

def generate_profiles(clients):

    profiles = []

    for client in clients:

        client_id = client["SK_CURR_ID"]

        # Identite reproductible pour chaque client
        fake.seed_instance(client_id)

        profile = {
            "SK_CURR_ID": client_id,
            "FirstName": fake.first_name(),
            "LastName": fake.last_name(),
            "PhotoURL": AVATAR_URL,

            # Conservation des donnees Databricks
            "AMT_INCOME_TOTAL": client["AMT_INCOME_TOTAL"],
            "DAYS_EMPLOYED": client["DAYS_EMPLOYED"],

            # Tracabilite des donnees
            "is_synthetic_profile": True,
            "data_source": "Databricks test.csv",
            "identity_source": "Faker fr_FR"
        }

        profiles.append(profile)

    return profiles


# =====================================================
# 4. ALIMENTATION DE MONGODB
# =====================================================

def populate_mongodb(profiles):

    if not MONGODB_URI:
        raise ValueError(
            "MONGODB_URI absente du fichier .env"
        )

    with MongoClient(
        MONGODB_URI,
        serverSelectionTimeoutMS=10000
    ) as mongo_client:

        mongo_client.admin.command("ping")

        collection = mongo_client[DB_NAME][COLLECTION_NAME]

        print("Connexion MongoDB : OK")

        count_before = collection.count_documents({})

        print("Documents avant :", count_before)

        # Garantir l'unicite des identifiants
        collection.create_index(
            "SK_CURR_ID",
            unique=True
        )

        operations = []

        for profile in profiles:

            operations.append(
                UpdateOne(
                    {"SK_CURR_ID": profile["SK_CURR_ID"]},
                    {"$set": profile},
                    upsert=True
                )
            )

        result = collection.bulk_write(
            operations,
            ordered=True
        )

        count_after = collection.count_documents({})

        print("\n--- RESULTATS MONGODB ---")
        print("Documents inseres :", result.upserted_count)
        print("Documents retrouves :", result.matched_count)
        print("Documents modifies :", result.modified_count)
        print("Documents apres :", count_after)


# =====================================================
# 5. VERIFICATION DES CLIENTS DE REFERENCE
# =====================================================

def show_reference_profiles(profiles):

    reference_ids = {120194, 119759}

    print("\n--- CLIENTS DE REFERENCE ---")

    for profile in profiles:

        if profile["SK_CURR_ID"] in reference_ids:

            print("\nIdentifiant :", profile["SK_CURR_ID"])
            print("Prenom :", profile["FirstName"])
            print("Nom :", profile["LastName"])
            print("Revenu :", profile["AMT_INCOME_TOTAL"])
            print("Anciennete brute :", profile["DAYS_EMPLOYED"])
            print("Profil fictif :", profile["is_synthetic_profile"])


# =====================================================
# 6. EXECUTION PRINCIPALE
# =====================================================

def main():

    parser = argparse.ArgumentParser(
        description="Alimentation MongoDB - Risk Banking"
    )

    parser.add_argument(
        "--apply",
        action="store_true",
        help="Autoriser l'ecriture dans MongoDB"
    )

    args = parser.parse_args()

    print("========================================")
    print("RISK BANKING - PREPARATION MONGODB")
    print("========================================")

    clients = load_clients()

    print("Clients charges :", len(clients))
    print("Validation des donnees : OK")

    profiles = generate_profiles(clients)

    print("Profils generes :", len(profiles))

    show_reference_profiles(profiles)

    if args.apply:

        print("\nMode : INSERTION MONGODB")

        populate_mongodb(profiles)

    else:

        print("\nMode : SIMULATION")
        print("Aucune modification de MongoDB.")
        print("Simulation terminee avec succes.")


if __name__ == "__main__":
    main()
