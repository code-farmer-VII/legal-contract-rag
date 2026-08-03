import asyncio
from typing import Any

from fastapi import HTTPException

from app.config import get_settings
from app.db.database import AsyncSessionLocal
from app.embeddings.service import EmbeddingService
from app.query_rewrite.service import QueryRewriteService
from app.retrieval.vector.vector_store import VectorStore
from app.reranker.service import RerankerService

settings = get_settings()

try:
    from langchain_openai import ChatOpenAI
    from langchain_core.messages import HumanMessage, SystemMessage
except ImportError:  # pragma: no cover
    ChatOpenAI = None
    HumanMessage = None
    SystemMessage = None

try:
    from langgraph.graph import StateGraph, END
except ImportError:  # pragma: no cover
    StateGraph = None
    END = None


class RAGState(dict):
    query: str
    rewritten_query: str | None
    retrieved_chunks: list[Any]
    reranked_chunks: list[Any]
    answer: str
    citations: list[dict]
    confidence_score: float


class RAGAgent:
    def __init__(self) -> None:
        self.vector_store = VectorStore()
        self.reranker = RerankerService()
        self.query_rewriter = QueryRewriteService()
        self.embedder = EmbeddingService()
        self.llm = None
        if ChatOpenAI is not None and settings.openai_api_key:
            self.llm = ChatOpenAI(model=settings.openai_model, api_key=settings.openai_api_key, temperature=0.2)
        self.graph = self._build_graph() if StateGraph is not None else None

    def _build_graph(self) -> Any | None:
        if StateGraph is None:
            return None

        workflow = StateGraph(RAGState)
        workflow.add_node("rewrite", self._rewrite_query)
        workflow.add_node("retrieve", self._retrieve)
        workflow.add_node("rerank", self._rerank)
        workflow.add_node("generate", self._generate)
        workflow.set_entry_point("rewrite")
        workflow.add_edge("rewrite", "retrieve")
        workflow.add_edge("retrieve", "rerank")
        workflow.add_edge("rerank", "generate")
        workflow.add_edge("generate", END)
        return workflow.compile()

    async def _rewrite_query(self, state: RAGState) -> RAGState:
        rewritten = await self.query_rewriter.hyde_rewrite(state["query"])
        state["rewritten_query"] = rewritten
        return state

    async def _retrieve(self, state: RAGState) -> RAGState:
        async with AsyncSessionLocal() as db:
            query_embedding = await self.embedder.embed_query(state.get("rewritten_query") or state["query"])
            chunks = await self.vector_store.hybrid_search(
                db,
                state["query"],
                query_embedding,
                top_k=settings.retrieval_top_k,
            )
            state["retrieved_chunks"] = chunks
        return state

    async def _rerank(self, state: RAGState) -> RAGState:
        if not state["retrieved_chunks"]:
            state["reranked_chunks"] = []
            return state
        docs = [c.content for c in state["retrieved_chunks"]]
        ranked = self.reranker.rerank(state["query"], docs, top_k=settings.reranker_top_k)
        state["reranked_chunks"] = [(state["retrieved_chunks"][idx], score) for idx, score in ranked if idx < len(state["retrieved_chunks"])]
        return state

    async def _generate(self, state: RAGState) -> RAGState:
        if not state["reranked_chunks"]:
            state["answer"] = "I could not find relevant information to answer this question."
            state["citations"] = []
            state["confidence_score"] = 0.0
            return state

        context_parts = []
        citations = []
        for i, (chunk, score) in enumerate(state["reranked_chunks"]):
            context_parts.append(f"[{i + 1}] {chunk.content}")
            citations.append(
                {
                    "chunk_id": getattr(chunk, "id", None),
                    "document_id": getattr(chunk, "document_id", None),
                    "document_title": chunk.metadata_json.get("title") if getattr(chunk, "metadata_json", None) else "Unknown",
                    "content": chunk.content[:300],
                    "relevance_score": score,
                    "metadata": getattr(chunk, "metadata_json", {}),
                }
            )
        context = "\n\n".join(context_parts)

        if self.llm is None or HumanMessage is None or SystemMessage is None:
            answer = f"Based on the retrieved documents, I found {len(citations)} relevant chunks for the query."
        else:
            system_msg = SystemMessage(content="""You are a legal contract analysis assistant.
Answer based ONLY on the provided context. Cite sources using [1], [2], etc.
If uncertain, say so. Be concise and professional.""")
            human_msg = HumanMessage(content=f"""Context:
{context}

Question: {state['query']}

Provide a grounded answer with citations:""")
            response = await self.llm.ainvoke([system_msg, human_msg])
            answer = response.content

        avg_score = sum(c[1] for c in citations) / len(citations) if citations else 0.0
        confidence = min(avg_score * 1.2, 0.95)

        state["answer"] = answer
        state["citations"] = citations
        state["confidence_score"] = round(confidence, 3)
        return state

    async def query(
        self,
        query: str,
        strategy: str = "hybrid",
        top_k: int = 10,
        rerank: bool = True,
        rewrite_query: bool = True,
        filters: dict | None = None,
        include_citations: bool = True,
    ) -> dict[str, Any]:
        state = RAGState(
            query=query,
            rewritten_query=None,
            retrieved_chunks=[],
            reranked_chunks=[],
            answer="",
            citations=[],
            confidence_score=0.0,
        )

        if not rewrite_query or self.graph is None:
            async with AsyncSessionLocal() as db:
                query_embedding = await self.embedder.embed_query(query)
                chunks = await self.vector_store.hybrid_search(db, query, query_embedding, top_k=top_k)
                state["retrieved_chunks"] = chunks
            if rerank:
                state = await self._rerank(state)
            else:
                state["reranked_chunks"] = [(c, 0.5) for c in state["retrieved_chunks"]]
            state = await self._generate(state)
        else:
            result = await self.graph.ainvoke(state)
            state = result

        return {
            "answer": state["answer"],
            "citations": state["citations"] if include_citations else [],
            "confidence_score": state["confidence_score"],
            "query_rewrite": state.get("rewritten_query"),
        }
