import asyncio
from datetime import datetime
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.workers.celery_app import celery_app
from app.ingestion.crawler.web_crawler import WebCrawler
from app.ingestion.parser.factory import ParserFactory
from app.chunking.factory import ChunkerFactory
from app.embeddings.service import EmbeddingService
from app.db.models import Document, DocumentChunk, IngestionJob
from app.utils.config import get_settings
from app.utils.metrics import DOCUMENTS_INGESTED, CHUNKS_CREATED, ACTIVE_INGESTION_JOBS

settings = get_settings()

sync_database_url = settings.database_url.replace("+asyncpg", "+psycopg2")
sync_engine = create_engine(sync_database_url, future=True)
SessionLocal = sessionmaker(bind=sync_engine)


if celery_app is None:
    raise ImportError("Celery is required to run ingestion tasks")


@celery_app.task(bind=True, max_retries=3)
def process_document_ingestion(
    self,
    job_id: str,
    file_content: str | None,
    file_bytes: bytes | None,
    filename: str,
    source_type: str,
    chunk_strategy: str,
    user_id: str,
    metadata: dict,
) -> dict:
    ACTIVE_INGESTION_JOBS.inc()
    db = SessionLocal()

    try:
        job = db.query(IngestionJob).filter(IngestionJob.id == job_id).first()
        if job:
            job.status = "running"
            job.started_at = datetime.utcnow()
            db.commit()

        parser = ParserFactory.get_parser(source_type)
        content = file_bytes or (file_content.encode("utf-8") if file_content else b"")
        parsed = parser.parse(content, filename)

        doc = Document(
            id=str(uuid4()),
            title=parsed.title or filename or "Untitled",
            source_type=source_type,
            file_path=filename,
            metadata_json={**metadata, **parsed.metadata},
            status="processing",
            created_by=user_id,
        )
        db.add(doc)
        db.commit()

        chunker = ChunkerFactory.get_chunker(chunk_strategy)
        chunks = chunker.chunk(parsed.content, metadata={"document_id": str(doc.id), "title": doc.title})

        embedder = EmbeddingService()
        embeddings = asyncio.run(embedder.embed_batch([c.content for c in chunks]))

        for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
            db_chunk = DocumentChunk(
                id=str(uuid4()),
                document_id=doc.id,
                content=chunk.content,
                chunk_index=i,
                chunk_strategy=chunk_strategy,
                embedding=embedding,
                metadata_json=chunk.metadata,
            )
            db.add(db_chunk)

        doc.status = "completed"
        doc.chunk_count = len(chunks)
        db.commit()

        if job:
            job.status = "completed"
            job.document_id = doc.id
            job.progress_percent = 100
            job.completed_at = datetime.utcnow()
            db.commit()

        DOCUMENTS_INGESTED.labels(source_type=source_type).inc()
        CHUNKS_CREATED.labels(chunking_strategy=chunk_strategy).inc(len(chunks))

        return {"status": "completed", "document_id": str(doc.id), "chunks": len(chunks)}
    except Exception as exc:
        db.rollback()
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            db.commit()
        raise self.retry(countdown=60, exc=exc)
    finally:
        ACTIVE_INGESTION_JOBS.dec()
        db.close()


@celery_app.task(bind=True, max_retries=2)
def process_web_crawl(
    self,
    job_id: str,
    url: str,
    max_depth: int,
    max_pages: int,
    chunk_strategy: str,
    user_id: str,
    metadata: dict,
) -> dict:
    ACTIVE_INGESTION_JOBS.inc()
    db = SessionLocal()

    try:
        job = db.query(IngestionJob).filter(IngestionJob.id == job_id).first()
        if job:
            job.status = "running"
            job.started_at = datetime.utcnow()
            db.commit()

        crawler = WebCrawler(max_depth=max_depth, max_pages=max_pages)
        pages = asyncio.run(crawler.crawl(url))

        total_chunks = 0
        for page in pages:
            doc = Document(
                id=str(uuid4()),
                title=page.title or page.url,
                source_type="crawl",
                source_url=page.url,
                metadata_json={**metadata, **page.metadata},
                status="processing",
                created_by=user_id,
            )
            db.add(doc)
            db.commit()

            chunker = ChunkerFactory.get_chunker(chunk_strategy)
            chunks = chunker.chunk(page.content, metadata={"document_id": str(doc.id), "url": page.url})
            embedder = EmbeddingService()
            embeddings = asyncio.run(embedder.embed_batch([c.content for c in chunks]))

            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                db_chunk = DocumentChunk(
                    id=str(uuid4()),
                    document_id=doc.id,
                    content=chunk.content,
                    chunk_index=i,
                    chunk_strategy=chunk_strategy,
                    embedding=embedding,
                    metadata_json=chunk.metadata,
                )
                db.add(db_chunk)

            doc.status = "completed"
            doc.chunk_count = len(chunks)
            db.commit()
            total_chunks += len(chunks)

            DOCUMENTS_INGESTED.labels(source_type="crawl").inc()
            CHUNKS_CREATED.labels(chunking_strategy=chunk_strategy).inc(len(chunks))

        if job:
            job.status = "completed"
            job.progress_percent = 100
            job.completed_at = datetime.utcnow()
            db.commit()

        return {"status": "completed", "pages": len(pages), "chunks": total_chunks}
    except Exception as exc:
        db.rollback()
        if job:
            job.status = "failed"
            job.error_message = str(exc)
            db.commit()
        raise self.retry(countdown=60, exc=exc)
    finally:
        ACTIVE_INGESTION_JOBS.dec()
        db.close()
