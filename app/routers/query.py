from fastapi import APIRouter, HTTPException, status

from app.agents.rag_agent import RAGAgent
from app.schemas.query import QueryRequest, QueryResponse

router = APIRouter()


@router.post("/query", response_model=QueryResponse)
async def query_documents(request: QueryRequest) -> QueryResponse:
    agent = RAGAgent()
    try:
        result = await agent.query(
            query=request.query,
            strategy=request.strategy or "hybrid",
            top_k=request.top_k or 10,
            rerank=request.rerank,
            rewrite_query=request.rewrite_query,
            filters=request.filters,
            include_citations=request.include_citations,
        )
        return QueryResponse(**result)
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))
