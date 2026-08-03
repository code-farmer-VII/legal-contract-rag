from typing import Any

from app.config import get_settings

settings = get_settings()

try:
    from openai import AsyncOpenAI
except ImportError:  # pragma: no cover
    AsyncOpenAI = None


class EmbeddingService:
    def __init__(self, model: str | None = None) -> None:
        self.model = model or settings.openai_embedding_model
        self.dimension = 1536
        if AsyncOpenAI is not None and settings.openai_api_key:
            self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        else:
            self.client = None

    async def embed_text(self, text: str) -> list[float]:
        if self.client is None:
            return [0.0] * self.dimension
        response = await self.client.embeddings.create(model=self.model, input=text)
        return response.data[0].embedding

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if self.client is None:
            return [[0.0] * self.dimension for _ in texts]
        response = await self.client.embeddings.create(model=self.model, input=texts)
        return [item.embedding for item in response.data]

    async def embed_query(self, query: str) -> list[float]:
        return await self.embed_text(query)
