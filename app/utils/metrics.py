from prometheus_client import Counter, Gauge

DOCUMENTS_INGESTED = Counter(
    "documents_ingested_total",
    "Total number of documents ingested.",
    ["source_type"],
)
CHUNKS_CREATED = Counter(
    "document_chunks_created_total",
    "Total number of document chunks created.",
    ["chunking_strategy"],
)
ACTIVE_INGESTION_JOBS = Gauge(
    "active_ingestion_jobs",
    "Number of active ingestion jobs.",
)
