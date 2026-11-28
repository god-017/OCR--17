"""
Hybrid Document Retrieval Engine (FTS5 BM25 + Vector Similarity).
Uses Reciprocal Rank Fusion (RRF) to combine lexical precision with semantic recall.
Preserves page-level citations for strict grounding.
"""
import json
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database.models import DocumentChunk, Document
from app.services.embeddings import embedding_service, l2_normalize

logger = logging.getLogger(__name__)

def cosine_similarity(v1: List[float], v2: List[float]) -> float:
    if not v1 or not v2 or len(v1) != len(v2):
        return 0.0
    # Both vectors are already L2 normalized
    return sum(a * b for a, b in zip(v1, v2))

async def search_hybrid(
    db: Session,
    query: str,
    notebook_id: Optional[str] = None,
    document_id: Optional[str] = None,
    top_k: int = 6
) -> List[Dict[str, Any]]:
    """
    Hybrid search across document chunks with Reciprocal Rank Fusion.
    Guarantees page_number, filename, and chunk metadata are preserved.
    """
    clean_query = query.strip()
    if not clean_query:
        return []

    # 1. Lexical search via SQLite FTS5
    fts_rankings: Dict[str, int] = {}
    fts_scores: Dict[str, float] = {}

    # Sanitize query for FTS5 (escape special chars)
    sanitized_q = " ".join(f'"{word}"' for word in clean_query.replace('"', '').split() if word)
    if sanitized_q:
        try:
            sql = """
                SELECT chunk_id, bm25(chunks_fts) as rank_score
                FROM chunks_fts
                WHERE chunks_fts MATCH :query
                ORDER BY rank_score ASC
                LIMIT 30;
            """
            rows = db.execute(text(sql), {"query": sanitized_q}).fetchall()
            for idx, row in enumerate(rows):
                chunk_id = row[0]
                fts_rankings[chunk_id] = idx + 1
                fts_scores[chunk_id] = float(row[1])
        except Exception as e:
            logger.debug(f"FTS5 match error: {e}")

    # 2. Vector search: fetch candidate chunks within notebook / doc scope
    query_vector = await embedding_service.get_embedding(clean_query)

    query_filter = db.query(DocumentChunk).join(Document, DocumentChunk.document_id == Document.id)
    if notebook_id:
        query_filter = query_filter.filter(Document.notebook_id == notebook_id)
    if document_id:
        query_filter = query_filter.filter(DocumentChunk.document_id == document_id)

    # Candidate pool
    candidates = query_filter.all()

    # Calculate vector similarity
    scored_candidates = []
    for chunk in candidates:
        vec_sim = 0.0
        if chunk.embedding_json:
            try:
                emb = json.loads(chunk.embedding_json)
                vec_sim = cosine_similarity(query_vector, emb)
            except Exception:
                pass
        scored_candidates.append((chunk, vec_sim))

    # Sort by vector similarity descending
    scored_candidates.sort(key=lambda x: x[1], reverse=True)

    vec_rankings: Dict[str, int] = {}
    chunk_map: Dict[str, DocumentChunk] = {}
    for idx, (chunk, score) in enumerate(scored_candidates[:40]):
        vec_rankings[chunk.id] = idx + 1
        chunk_map[chunk.id] = chunk

    for chunk in candidates:
        chunk_map[chunk.id] = chunk

    # 3. Reciprocal Rank Fusion (RRF)
    # RRF score = sum( 1 / (60 + rank) )
    all_chunk_ids = set(fts_rankings.keys()).union(set(vec_rankings.keys()))
    if not all_chunk_ids and candidates:
        # Fallback to top vector candidates if FTS returned nothing
        all_chunk_ids = {c.id for c, _ in scored_candidates[:top_k]}

    rrf_scores = []
    k_constant = 60
    for cid in all_chunk_ids:
        chunk = chunk_map.get(cid)
        if not chunk:
            continue
        
        # Verify scope
        if notebook_id and chunk.document and chunk.document.notebook_id != notebook_id:
            continue
        if document_id and chunk.document_id != document_id:
            continue

        fts_rank = fts_rankings.get(cid, 999)
        vec_rank = vec_rankings.get(cid, 999)

        score = (1.0 / (k_constant + fts_rank)) + (1.2 / (k_constant + vec_rank))
        rrf_scores.append((chunk, score))

    # Sort descending by fused RRF score
    rrf_scores.sort(key=lambda x: x[1], reverse=True)
    top_results = rrf_scores[:top_k]

    formatted_results = []
    for rank_idx, (chunk, score) in enumerate(top_results, start=1):
        formatted_results.append({
            "chunk_id": chunk.id,
            "document_id": chunk.document_id,
            "filename": chunk.source_filename,
            "page_number": chunk.page_number,
            "chunk_index": chunk.chunk_index,
            "text": chunk.extracted_text,
            "char_start": chunk.char_start,
            "char_end": chunk.char_end,
            "score": round(score, 4),
            "citation_index": rank_idx
        })

    return formatted_results
