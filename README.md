# Enterprise RAG Platform

Production-grade Retrieval-Augmented Generation platform for legal contract intelligence.

## Architecture

React / Next.js UI → FastAPI Gateway → Document Service / Search API
                                    ↓
                        Celery Worker + Redis Queue
                                    ↓
        PostgreSQL + pgvector ← Embedding Service ← OpenAI

## Quick Start

```bash
# 1. Clone and setup
cp .env.example .env
# Edit .env with your API keys

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start API
uvicorn app.main:app --reload

# 4. Start worker
celery -A app.workers.celery_app worker --loglevel=info
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/auth/register` | Register user |
| POST | `/api/v1/auth/login` | Login |
| POST | `/api/v1/ingestion/upload` | Upload document |
| POST | `/api/v1/ingestion/crawl` | Crawl website |
| POST | `/api/v1/query` | RAG query |
| GET | `/health` | Health check |
| GET | `/metrics` | Prometheus metrics |

## Advanced RAG Features

- **Multi-Source Ingestion**: PDF, DOCX, HTML, Markdown, Web Crawling
- **Chunking Strategies**: Recursive, Semantic, Parent-Child, Sliding Window
- **Hybrid Retrieval**: Dense vectors + BM25 with RRF fusion
- **Query Rewriting**: HyDE, Query Expansion
- **Reranking**: Cross-encoder + Cohere
- **Evaluation**: Ragas metrics + custom Precision/Recall@K

## Development

```bash
# Linting
ruff check app/ tests/
black app/ tests/
mypy app/

# Testing
pytest tests/unit -v
pytest tests/integration -v
```

## License

MIT
