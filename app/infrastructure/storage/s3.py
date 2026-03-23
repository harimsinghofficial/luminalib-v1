"""S3 / MinIO implementation of StorageProvider."""

import uuid
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

from app.core.interfaces.storage import StorageProvider


class S3StorageProvider(StorageProvider):
    """Store files in an S3-compatible bucket (AWS S3 or MinIO)."""

    def __init__(
        self,
        endpoint_url: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        region: str = "us-east-1",
    ) -> None:
        self._bucket = bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
        )
        # Ensure bucket exists
        try:
            self._client.head_bucket(Bucket=bucket)
        except ClientError:
            self._client.create_bucket(Bucket=bucket)

    async def save(self, filename: str, content: bytes) -> str:
        ext = Path(filename).suffix or ".bin"
        key = f"{uuid.uuid4().hex}{ext}"
        self._client.put_object(Bucket=self._bucket, Key=key, Body=content)
        return key

    async def load(self, key: str) -> bytes:
        resp = self._client.get_object(Bucket=self._bucket, Key=key)
        return resp["Body"].read()

    async def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)

    async def exists(self, key: str) -> bool:
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
            return True
        except ClientError:
            return False
