from typing import Any

from app.config import get_settings

settings = get_settings()

try:
    from langchain_openai import ChatOpenAI
    from langchain_core.messages import HumanMessage, SystemMessage
except ImportError:  # pragma: no cover
    ChatOpenAI = None
    HumanMessage = None
    SystemMessage = None


class QueryRewriteService:
    def __init__(self) -> None:
        if ChatOpenAI is not None and settings.openai_api_key:
            self.llm = ChatOpenAI(model=settings.openai_model, api_key=settings.openai_api_key, temperature=0.1)
        else:
            self.llm = None

    async def expand_query(self, query: str) -> list[str]:
        if self.llm is None:
            return [query, f"{query} summary", f"{query} details"]

        prompt = f"""Generate 3 alternative phrasings of the query to improve retrieval.
Query: {query}
Return only the variations, one per line:"""
        response = await self.llm.ainvoke(prompt)
        variations = [line.strip() for line in response.content.split("\n") if line.strip()]
        return [query] + variations[:3]

    async def hyde_rewrite(self, query: str) -> str:
        if self.llm is None:
            return f"A concise explanation of: {query}"

        prompt = f"""Write a short passage that would answer this legal question.
Question: {query}
Passage:"""
        response = await self.llm.ainvoke(prompt)
        return response.content.strip()

    async def rewrite(self, query: str, strategy: str = "expand") -> str | list[str]:
        if strategy == "expand":
            return await self.expand_query(query)
        if strategy == "hyde":
            return await self.hyde_rewrite(query)
        return query
