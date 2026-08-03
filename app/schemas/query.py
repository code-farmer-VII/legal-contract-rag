from pydantic import BaseModel


class QueryRequest(BaseModel):
    query: str
    strategy: str | None = "hybrid"
    top_k: int | None = 10
    rerank: bool = True
    rewrite_query: bool = True
    filters: dict | None = None
    include_citations: bool = True


class QueryResponse(BaseModel):
    answer: str
    citations: list[dict]
    confidence_score: float
    query_rewrite: str | None = None
