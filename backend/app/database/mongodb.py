from pymongo import MongoClient

from app.core.config import settings


mongo_client = MongoClient(
    settings.MONGODB_URL,
    maxPoolSize=20,
    minPoolSize=0,
    serverSelectionTimeoutMS=5000,
    connectTimeoutMS=5000,
    socketTimeoutMS=5000
)


mongo_db = mongo_client[
    settings.MONGODB_DATABASE
]


def get_mongo_db():
    return mongo_db


def check_mongo_connection():
    mongo_client.admin.command("ping")

    return True