import os

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db.database import AsyncSessionLocal
from app.db.models import IngestionJob
from app.schemas.ingestion import CrawlRequest, CrawlResponse, UploadResponse

settings = get_settings()
router = APIRouter()

try:
    from app.workers.tasks import process_document_ingestion, process_web_crawl
except ImportError:  # pragma: no cover
    process_document_ingestion = None
    process_web_crawl = None


def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        yield session


def _guess_source_type(filename: str | None) -> str:
    if not filename:
        return "text"
    extension = os.path.splitext(filename)[1].lower().strip(".")
    if extension in {"pdf"}:
        return "pdf"
    if extension in {"docx", "doc"}:
        return "docx"
    if extension in {"html", "htm"}:
        return "html"
    if extension in {"md", "markdown"}:
        return "markdown"
    return "text"


@router.post("/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    chunk_strategy: str = "recursive",
    db: AsyncSession = Depends(get_db),
) -> UploadResponse:
    contents = await file.read()
    job = IngestionJob(
        user_id=None,
        job_type="upload",
        status="pending",
        progress_percent=0,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    source_type = _guess_source_type(file.filename)
    if process_document_ingestion:
        try:
            process_document_ingestion.delay(
                job.id,
                None,
                contents,
                file.filename,
                source_type,
                chunk_strategy,
                None,
                {},
            )
        except Exception as exc:
            job.status = "failed"
            job.error_message = str(exc)
            await db.commit()
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Unable to queue ingestion job")
    else:
        job.status = "failed"
        job.error_message = "Celery unavailable"
        await db.commit()
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Ingestion worker not available")

    return UploadResponse(job_id=job.id, status=job.status)


@router.post("/crawl", response_model=CrawlResponse)
async def crawl_site(request: CrawlRequest, db: AsyncSession = Depends(get_db)) -> CrawlResponse:
    job = IngestionJob(
        user_id=None,
        job_type="crawl",
        status="pending",
        progress_percent=0,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    if process_web_crawl:
        try:
            process_web_crawl.delay(
                job.id,
                request.url,
                request.max_depth,
                request.max_pages,
                request.chunk_strategy,
                None,
                {},
            )
        except Exception as exc:
            job.status = "failed"
            job.error_message = str(exc)
            await db.commit()
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Unable to queue crawl job")
    else:
        job.status = "failed"
        job.error_message = "Celery unavailable"
        await db.commit()
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Crawl worker not available")

    return CrawlResponse(job_id=job.id, status=job.status)
