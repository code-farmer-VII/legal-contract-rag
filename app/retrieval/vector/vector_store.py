import math
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import DocumentChunk
from app.embeddings.service import EmbeddingService


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


class VectorStore:
    def __init__(self) -> None:
        self.embedding_service = EmbeddingService()

    async def similarity_search(
        self,
        db: AsyncSession,
        query_embedding: list[float],
        top_k: int = 10,
        filters: dict | None = None,
    ) -> list[DocumentChunk]:
        query = select(DocumentChunk)
        if filters:
            if "document_id" in filters:
                query = query.where(DocumentChunk.document_id == filters["document_id"])
            if "chunk_strategy" in filters:
                query = query.where(DocumentChunk.chunk_strategy == filters["chunk_strategy"])

        result = await db.execute(query)
        candidates = result.scalars().all()
        scored = [
            (chunk, _cosine_similarity(chunk.embedding or [], query_embedding))
            for chunk in candidates
        ]
        scored.sort(key=lambda item: item[1], reverse=True)
        return [item[0] for item in scored[:top_k]]

    async def hybrid_search(
        self,
        db: AsyncSession,
        query_text: str,
        query_embedding: list[float],
        top_k: int = 10,
        alpha: float = 0.7,
    ) -> list[DocumentChunk]:
        result = await db.execute(select(DocumentChunk))
        candidates = result.scalars().all()

        scored: list[tuple[DocumentChunk, float]] = []
        query_lower = query_text.lower()

        for chunk in candidates:
            vector_score = _cosine_similarity(chunk.embedding or [], query_embedding)
            text_score = 1.0 if query_lower in chunk.content.lower() else 0.0
            score = alpha * vector_score + (1 - alpha) * text_score
            scored.append((chunk, score))

        scored.sort(key=lambda item: item[1], reverse=True)
        return [chunk for chunk, _ in scored[:top_k]]
