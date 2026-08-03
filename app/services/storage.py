import os
import tempfile
from pathlib import Path
from typing import Any

from app.config import get_settings

settings = get_settings()

try:
    from minio import Minio
    from minio.error import S3Error
except ImportError:  # pragma: no cover
    Minio = None
    S3Error = Exception


class StorageService:
    def __init__(self) -> None:
        self.local_root = Path("storage")
        self.local_root.mkdir(parents=True, exist_ok=True)
        self.use_minio = Minio is not None and settings.minio_endpoint and settings.minio_access_key and settings.minio_secret_key
        self.client = None
        if self.use_minio:
            self.client = Minio(
                settings.minio_endpoint,
                access_key=settings.minio_access_key,
                secret_key=settings.minio_secret_key,
                secure=False,
            )
            if not self.client.bucket_exists(settings.minio_bucket):
                self.client.make_bucket(settings.minio_bucket)

    def save(self, filename: str, content: bytes) -> str:
        if self.client is not None:
            object_name = filename
            try:
                self.client.put_object(settings.minio_bucket, object_name, data=content, length=len(content))
                return f"minio://{settings.minio_bucket}/{object_name}"
            except S3Error:
                pass

        path = self.local_root / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        return str(path)

    def load(self, uri: str) -> bytes:
        if uri.startswith("minio://") and self.client is not None:
            _, bucket_key = uri.split("//", 1)
            bucket, object_name = bucket_key.split("/", 1)
            response = self.client.get_object(bucket, object_name)
            return response.read()
        return Path(uri).read_bytes()
