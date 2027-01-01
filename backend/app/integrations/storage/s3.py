import asyncio

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.integrations.base import PresignedUpload


class S3ObjectStorage:
    """S3-compatible private object storage adapter (MinIO / Cloudflare R2 / AWS S3)."""

    def __init__(
        self,
        endpoint_url: str,
        access_key: str,
        secret_key: str,
        bucket_name: str,
        region_name: str = "ap-south-1",
    ) -> None:
        self.bucket_name = bucket_name
        self._bucket_checked = False
        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint_url or None,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region_name,
            config=Config(signature_version="s3v4"),
        )

    def _ensure_bucket_sync(self) -> None:
        if self._bucket_checked:
            return
        try:
            self._client.head_bucket(Bucket=self.bucket_name)
        except ClientError:
            try:
                self._client.create_bucket(Bucket=self.bucket_name)
            except ClientError:
                pass
        self._bucket_checked = True

    def _presign_put_sync(
        self, object_key: str, content_type: str, expires_seconds: int
    ) -> str:
        self._ensure_bucket_sync()
        return self._client.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": self.bucket_name,
                "Key": object_key,
                "ContentType": content_type,
            },
            ExpiresIn=expires_seconds,
        )

    def _presign_get_sync(self, object_key: str, expires_seconds: int) -> str:
        return self._client.generate_presigned_url(
            ClientMethod="get_object",
            Params={"Bucket": self.bucket_name, "Key": object_key},
            ExpiresIn=expires_seconds,
        )

    async def create_presigned_upload(
        self,
        object_key: str,
        content_type: str,
        expires_seconds: int = 300,
    ) -> PresignedUpload:
        url = await asyncio.to_thread(
            self._presign_put_sync, object_key, content_type, expires_seconds
        )
        return PresignedUpload(
            upload_url=url,
            object_key=object_key,
            expires_in_seconds=expires_seconds,
        )

    def _put_bytes_sync(self, object_key: str, data: bytes, content_type: str) -> str:
        self._ensure_bucket_sync()
        self._client.put_object(
            Bucket=self.bucket_name,
            Key=object_key,
            Body=data,
            ContentType=content_type,
        )
        return object_key

    async def put_bytes(
        self,
        object_key: str,
        data: bytes,
        content_type: str,
    ) -> str:
        return await asyncio.to_thread(self._put_bytes_sync, object_key, data, content_type)

    async def create_presigned_download(
        self,
        object_key: str,
        expires_seconds: int = 300,
    ) -> str:
        return await asyncio.to_thread(
            self._presign_get_sync, object_key, expires_seconds
        )
