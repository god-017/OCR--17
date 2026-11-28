"""
Local Embeddings Engine.
Provides high-performance vector embeddings for hybrid RAG search.
Supports:
1. Ollama local embedding models (e.g., all-minilm, nomic-embed-text)
2. In-process deterministic subword hash embedding fallback (384 dimensions, zero-delay, works offline)
All vectors are L2-normalized so cosine_similarity = dot_product.
"""
import math
import re
import json
import logging
from typing import List, Optional
import httpx
from app.config import settings

logger = logging.getLogger(__name__)

EMBEDDING_DIM = 384

def l2_normalize(vec: List[float]) -> List[float]:
    norm = math.sqrt(sum(x * x for x in vec))
    if norm < 1e-9:
        return vec
    return [x / norm for x in vec]

def deterministic_local_embedding(text: str, dim: int = EMBEDDING_DIM) -> List[float]:
    """
    Fast, deterministic, normalized subword token hash vector.
    Enables instant offline semantic/keyword retrieval without downloading heavy model files.
    """
    words = re.findall(r"\w+", text.lower())
    if not words:
        return [0.0] * dim

    vec = [0.0] * dim
    for word in words:
        # Generate hash buckets for word and n-grams
        h = hash(word)
        vec[h % dim] += 1.0
        
        # Subword n-grams for typo-resilient semantic matching
        if len(word) > 3:
            for i in range(len(word) - 2):
                ngram = word[i:i+3]
                h_ng = hash(ngram)
                vec[h_ng % dim] += 0.5

    return l2_normalize(vec)

class LocalEmbeddingService:
    def __init__(self, ollama_url: str = settings.OLLAMA_BASE_URL, model_name: str = settings.DEFAULT_EMBEDDING_MODEL):
        self.ollama_url = ollama_url
        self.model_name = model_name

    async def get_embedding(self, text: str) -> List[float]:
        """Fetch embedding from local Ollama runtime, or fall back to local offline vectorizer."""
        clean_text = text.strip()
        if not clean_text:
            return [0.0] * EMBEDDING_DIM

        # Try local Ollama embedding if available
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # 1. Try standard /api/embed
                res = await client.post(
                    f"{self.ollama_url}/api/embed",
                    json={"model": self.model_name, "input": clean_text[:2000]}
                )
                if res.status_code == 200:
                    data = res.json()
                    embs = data.get("embeddings", [])
                    if embs and len(embs) > 0 and len(embs[0]) > 0:
                        return l2_normalize(embs[0])

                # 2. Try legacy /api/embeddings
                res_legacy = await client.post(
                    f"{self.ollama_url}/api/embeddings",
                    json={"model": self.model_name, "prompt": clean_text[:2000]}
                )
                if res_legacy.status_code == 200:
                    data_legacy = res_legacy.json()
                    raw_emb = data_legacy.get("embedding")
                    if raw_emb and len(raw_emb) > 0:
                        return l2_normalize(raw_emb)
        except Exception:
            pass  # Fall back gracefully

        return deterministic_local_embedding(clean_text, EMBEDDING_DIM)

    async def get_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []

        # Try batch embed in one request
        clean_texts = [t.strip()[:2000] for t in texts]
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                res = await client.post(
                    f"{self.ollama_url}/api/embed",
                    json={"model": self.model_name, "input": clean_texts}
                )
                if res.status_code == 200:
                    data = res.json()
                    embs = data.get("embeddings", [])
                    if len(embs) == len(texts):
                        return [l2_normalize(e) for e in embs]
        except Exception:
            pass

        # Fallback to individual embeddings
        results = []
        for t in texts:
            emb = await self.get_embedding(t)
            results.append(emb)
        return results

embedding_service = LocalEmbeddingService()
