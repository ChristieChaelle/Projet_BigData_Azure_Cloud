# Test de connexion à MongoDB Atlas

import os
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

# Chargement des variables d'environnement
load_dotenv()

MONGODB_URI = os.getenv("MONGODB_URI")

# Vérification de la configuration
if not MONGODB_URI:
    raise ValueError("La variable MONGODB_URI est absente.")

# Test de connexion au cluster
try:
    with MongoClient(
        MONGODB_URI,
        serverSelectionTimeoutMS=10000
    ) as client:

        client.admin.command("ping")

        print("Connexion à MongoDB Atlas réussie.")

except PyMongoError as e:
    print("Échec de la connexion à MongoDB Atlas.")
    print(f"Type d'erreur : {type(e).__name__}")