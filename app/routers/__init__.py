from .auth import router as auth_router
from .health import router as health_router
from .ingestion import router as ingestion_router
from .query import router as query_router

__all__ = ["auth_router", "health_router", "ingestion_router", "query_router"]
