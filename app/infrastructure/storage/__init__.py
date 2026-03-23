"""Storage backend factory — returns the correct provider based on config."""

from app.config import settings
from app.core.interfaces.storage import StorageProvider


def get_storage_provider() -> StorageProvider:
    """Instantiate the configured storage backend."""
    if settings.storage_backend == "s3":
        from app.infrastructure.storage.s3 import S3StorageProvider

        return S3StorageProvider(
            endpoint_url=settings.s3_endpoint_url,
            access_key=settings.s3_access_key,
            secret_key=settings.s3_secret_key,
            bucket=settings.s3_bucket_name,
            region=settings.s3_region,
        )

    from app.infrastructure.storage.local import LocalStorageProvider

    return LocalStorageProvider(base_path=settings.local_storage_path)
