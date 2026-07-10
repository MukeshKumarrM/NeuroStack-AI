"""
Object storage service using MinIO.
Falls back gracefully when MinIO is unavailable (dev mode).
"""
from minio import Minio
from minio.error import S3Error
from config import settings
import io
import logging

logger = logging.getLogger(__name__)

_client: Minio | None = None


def get_client() -> Minio | None:
    global _client
    if _client is None:
        try:
            _client = Minio(
                settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=settings.MINIO_SECURE,
            )
            # Ensure bucket exists
            if not _client.bucket_exists(settings.MINIO_BUCKET):
                _client.make_bucket(settings.MINIO_BUCKET)
            logger.info("MinIO connected.")
        except Exception as e:
            logger.warning(f"MinIO unavailable: {e} — using local fallback")
            _client = None
    return _client


def upload_bytes(data: bytes, object_name: str, content_type: str = "application/octet-stream") -> str:
    client = get_client()
    if client is None:
        return f"local://{object_name}"
    try:
        client.put_object(
            settings.MINIO_BUCKET, object_name,
            io.BytesIO(data), len(data),
            content_type=content_type
        )
        return f"minio://{settings.MINIO_BUCKET}/{object_name}"
    except S3Error as e:
        logger.error(f"MinIO upload error: {e}")
        return f"local://{object_name}"


def download_bytes(object_name: str) -> bytes | None:
    client = get_client()
    if client is None:
        return None
    try:
        response = client.get_object(settings.MINIO_BUCKET, object_name)
        return response.read()
    except S3Error as e:
        logger.error(f"MinIO download error: {e}")
        return None


def delete_object(object_name: str) -> bool:
    client = get_client()
    if client is None:
        return True
    try:
        client.remove_object(settings.MINIO_BUCKET, object_name)
        return True
    except S3Error:
        return False


def get_presigned_url(object_name: str, expires_seconds: int = 3600) -> str | None:
    client = get_client()
    if client is None:
        return None
    try:
        from datetime import timedelta
        return client.presigned_get_object(
            settings.MINIO_BUCKET, object_name,
            expires=timedelta(seconds=expires_seconds)
        )
    except S3Error as e:
        logger.error(f"MinIO presign error: {e}")
        return None
