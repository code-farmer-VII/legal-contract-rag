from pydantic import BaseModel, Field, HttpUrl


class UploadResponse(BaseModel):
    job_id: str
    status: str


class CrawlRequest(BaseModel):
    url: HttpUrl
    max_depth: int = Field(2, ge=1, le=5)
    max_pages: int = Field(10, ge=1, le=100)
    chunk_strategy: str = Field("recursive")


class CrawlResponse(BaseModel):
    job_id: str
    status: str
