
from pymongo import MongoClient, ASCENDING
from app.core.config import settings


def _build_client() -> MongoClient:
    """
    Build a MongoDB client.
    Atlas connections use TLS by default through this configuration.
    """
    url = settings.mongodb_url.strip()

    if url.startswith("mongodb+srv://") or "mongodb.net" in url:
        return MongoClient(
            url,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=20000,
            socketTimeoutMS=20000,
            tls=True,
            tlsAllowInvalidCertificates=False,
            retryWrites=True,
        )

    # Local MongoDB (Docker Compose or localhost) — no TLS
    return MongoClient(
        url,
        serverSelectionTimeoutMS=5000,
        connectTimeoutMS=20000,
        socketTimeoutMS=20000,
    )


client = _build_client()
db = client[settings.mongodb_database]


def ensure_indexes():
    db.users.create_index([("email", ASCENDING)], unique=True)
    db.generations.create_index([("user_id", ASCENDING), ("created_at", -1)])
    db.feedback.create_index([("user_id", ASCENDING), ("created_at", -1)])


def ping():
    client.admin.command("ping")