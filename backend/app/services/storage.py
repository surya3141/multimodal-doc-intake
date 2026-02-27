"""
S3 Storage Service
Handles document upload, download, and presigned URL generation for AWS S3.
"""

import io
import uuid
from datetime import datetime
from typing import Optional

import structlog

from app.config import get_settings

logger = structlog.get_logger()
settings = get_settings()


class StorageService:
    """
    Service for managing document storage in AWS S3 (or S3-compatible stores).
    Supports MinIO/LocalStack for local development.
    """

    def __init__(self):
        self._client = None

    def _get_client(self):
        """Lazy-initialize the S3 client."""
        if self._client is None:
            import boto3

            kwargs = {
                "service_name": "s3",
                "region_name": settings.aws_region,
            }
            if settings.aws_access_key_id:
                kwargs["aws_access_key_id"] = settings.aws_access_key_id
                kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
            if settings.s3_endpoint_url:
                kwargs["endpoint_url"] = settings.s3_endpoint_url

            self._client = boto3.client(**kwargs)
        return self._client

    def generate_s3_key(self, filename: str, prefix: str = "documents") -> str:
        """Generate a unique S3 object key with date-based partitioning."""
        today = datetime.utcnow()
        unique_id = uuid.uuid4().hex[:12]
        ext = filename.rsplit(".", 1)[-1] if "." in filename else "bin"
        return f"{prefix}/{today.year}/{today.month:02d}/{today.day:02d}/{unique_id}.{ext}"

    async def upload_file(
        self,
        file_bytes: bytes,
        s3_key: str,
        content_type: str = "application/octet-stream",
        metadata: Optional[dict] = None,
    ) -> str:
        """
        Upload a file to S3.

        Returns:
            The S3 key of the uploaded file.
        """
        try:
            client = self._get_client()
            extra_args = {"ContentType": content_type}
            if metadata:
                extra_args["Metadata"] = {k: str(v) for k, v in metadata.items()}

            client.upload_fileobj(
                Fileobj=io.BytesIO(file_bytes),
                Bucket=settings.s3_bucket_name,
                Key=s3_key,
                ExtraArgs=extra_args,
            )
            logger.info("File uploaded to S3", key=s3_key, size=len(file_bytes))
            return s3_key

        except Exception as e:
            logger.error("S3 upload failed", key=s3_key, error=str(e))
            raise

    async def download_file(self, s3_key: str) -> bytes:
        """Download a file from S3 and return its bytes."""
        try:
            client = self._get_client()
            response = client.get_object(
                Bucket=settings.s3_bucket_name,
                Key=s3_key,
            )
            data = response["Body"].read()
            logger.info("File downloaded from S3", key=s3_key, size=len(data))
            return data

        except Exception as e:
            logger.error("S3 download failed", key=s3_key, error=str(e))
            raise

    async def generate_presigned_url(
        self, s3_key: str, expiration: int = 3600
    ) -> str:
        """Generate a presigned URL for temporary access to an S3 object."""
        try:
            client = self._get_client()
            url = client.generate_presigned_url(
                "get_object",
                Params={
                    "Bucket": settings.s3_bucket_name,
                    "Key": s3_key,
                },
                ExpiresIn=expiration,
            )
            return url

        except Exception as e:
            logger.error("Presigned URL generation failed", key=s3_key, error=str(e))
            raise

    async def delete_file(self, s3_key: str) -> None:
        """Delete a file from S3."""
        try:
            client = self._get_client()
            client.delete_object(
                Bucket=settings.s3_bucket_name,
                Key=s3_key,
            )
            logger.info("File deleted from S3", key=s3_key)

        except Exception as e:
            logger.error("S3 delete failed", key=s3_key, error=str(e))
            raise

    async def ensure_bucket_exists(self) -> None:
        """Create the S3 bucket if it doesn't exist (useful for local dev)."""
        try:
            client = self._get_client()
            client.head_bucket(Bucket=settings.s3_bucket_name)
        except Exception:
            try:
                client = self._get_client()
                client.create_bucket(
                    Bucket=settings.s3_bucket_name,
                    CreateBucketConfiguration={
                        "LocationConstraint": settings.aws_region,
                    },
                )
                logger.info("S3 bucket created", bucket=settings.s3_bucket_name)
            except Exception as e:
                logger.error("Failed to create S3 bucket", error=str(e))
