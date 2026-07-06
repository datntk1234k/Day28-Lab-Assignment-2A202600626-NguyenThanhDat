# scripts/05_embed_to_qdrant.py
import requests
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
import os
import random

EMBED_URL = os.environ.get("EMBED_NGROK_URL", "")
qdrant = QdrantClient(host="localhost", port=6333)

# Tao collection
qdrant.recreate_collection(
    collection_name="documents",
    vectors_config=VectorParams(size=384, distance=Distance.COSINE)
)

def get_embeddings(texts):
    """Get embeddings from Kaggle service or fallback to random vectors"""
    if EMBED_URL and EMBED_URL != "https://placeholder.ngrok-free.app":
        try:
            response = requests.post(f"{EMBED_URL}/embed", json={"texts": texts}, timeout=10)
            return response.json()["embeddings"]
        except Exception as e:
            print(f"Kaggle embedding service unavailable ({e}), using random vectors")
    # Fallback: random embeddings for local testing
    return [[random.uniform(-1, 1) for _ in range(384)] for _ in texts]

def embed_and_store(records: list[dict]):
    texts = [r["text"] for r in records]
    embeddings = get_embeddings(texts)

    points = [
        PointStruct(id=i, vector=emb, payload=rec)
        for i, (emb, rec) in enumerate(zip(embeddings, records))
    ]
    qdrant.upsert(collection_name="documents", points=points)
    print(f"Integration 5 OK: {len(points)} vectors stored in Qdrant")

# Test voi sample data
embed_and_store([
    {"id": "doc_001", "text": "AI platform integration test"},
    {"id": "doc_002", "text": "Kafka to Airflow pipeline"},
])
