from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from app.config import get_settings
from app.logging import configure_logging
from app.routers import (
    auth_router,
    health_router,
    ingestion_router,
    query_router,
)

settings = get_settings()
configure_logging()

app = FastAPI(
    title="Enterprise RAG Platform",
    description="A scalable legal RAG platform for document ingestion, retrieval, and synthesis.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health_router)
app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(ingestion_router, prefix="/api/v1/ingestion", tags=["ingestion"])
app.include_router(query_router, prefix="/api/v1", tags=["query"])


@app.get("/metrics", response_class=Response)
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
