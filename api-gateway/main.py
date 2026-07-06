# api-gateway/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from prometheus_fastapi_instrumentator import Instrumentator
import httpx, os, time

app = FastAPI(title="AI Platform API Gateway")
Instrumentator().instrument(app).expose(app)  # Integration 9: Prometheus

VLLM_URL = os.environ.get("VLLM_URL", "")
QDRANT_URL = os.environ.get("QDRANT_URL", "http://qdrant:6333")


class ChatRequest(BaseModel):
    query: str
    embedding: Optional[List[float]] = None


@app.post("/api/v1/chat")
async def chat(req: ChatRequest):
    start = time.time()
    embedding = req.embedding or [0.0] * 384

    # 1. Vector search
    context = []
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            search_resp = await client.post(
                f"{QDRANT_URL}/collections/documents/points/search",
                json={"vector": embedding, "limit": 3}
            )
            context = search_resp.json().get("result", [])
    except Exception:
        context = []  # graceful degradation

    # 2. LLM inference
    if not VLLM_URL or "placeholder" in VLLM_URL:
        latency = (time.time() - start) * 1000
        return {
            "answer": f"[Fallback] vLLM not configured. Query: {req.query}. Context found: {len(context)} docs.",
            "latency_ms": round(latency, 2),
            "model": "fallback-local"
        }

    try:
        prompt = f"Context: {context}\n\nQuery: {req.query}"
        async with httpx.AsyncClient(timeout=30) as client:
            llm_resp = await client.post(f"{VLLM_URL}/v1/chat/completions", json={
                "model": "Qwen/Qwen2.5-7B-Instruct-GPTQ-Int4",
                "messages": [{"role": "user", "content": prompt}]
            })

        latency = (time.time() - start) * 1000
        result = llm_resp.json()

        return {
            "answer": result["choices"][0]["message"]["content"],
            "latency_ms": round(latency, 2),
            "model": result["model"]
        }
    except Exception as e:
        latency = (time.time() - start) * 1000
        return {
            "answer": f"[Error] LLM unavailable: {str(e)}. Query: {req.query}",
            "latency_ms": round(latency, 2),
            "model": "error-fallback"
        }


@app.get("/health")
def health():
    return {"status": "ok"}

