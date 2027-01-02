import asyncio
import hashlib
import hmac
import secrets
import time
from pathlib import Path
from urllib.parse import quote

from app.integrations.base import PresignedUpload


class LocalDiskObjectStorage:
    """HMAC-signed local disk ObjectStorage adapter for dev environments without MinIO/S3."""

    def __init__(
        self,
        root_dir: str,
        api_base_url: str = "http://127.0.0.1:8000",
        signing_secret: str | None = None,
    ) -> None:
        self.root_dir = Path(root_dir).resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.api_base_url = api_base_url.rstrip("/")
        self._secret = (signing_secret or secrets.token_hex(32)).encode()

    def _safe_path(self, object_key: str) -> Path:
        cleaned = object_key.lstrip("/").replace("\\", "/")
        candidate = (self.root_dir / cleaned).resolve()
        if candidate != self.root_dir and self.root_dir not in candidate.parents:
            raise ValueError("Invalid object key path")
        return candidate

    def _sign(self, op: str, object_key: str, exp: int) -> str:
        msg = f"{op}:{object_key}:{exp}".encode()
        return hmac.new(self._secret, msg, hashlib.sha256).hexdigest()

    def verify_signature(self, op: str, object_key: str, exp: int, sig: str) -> bool:
        if exp < int(time.time()):
            return False
        expected = self._sign(op, object_key, exp)
        return hmac.compare_digest(expected, sig)

    def _build_url(self, op: str, object_key: str, expires_seconds: int) -> str:
        exp = int(time.time()) + expires_seconds
        sig = self._sign(op, object_key, exp)
        encoded_key = quote(object_key.lstrip("/"), safe="/")
        return f"{self.api_base_url}/api/v1/storage/local/{encoded_key}?op={op}&exp={exp}&sig={sig}"

    def _write_sync(self, object_key: str, data: bytes) -> None:
        path = self._safe_path(object_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def _read_sync(self, object_key: str) -> bytes | None:
        path = self._safe_path(object_key)
        if not path.is_file():
            return None
        return path.read_bytes()

    async def create_presigned_upload(
        self,
        object_key: str,
        content_type: str,
        expires_seconds: int = 300,
    ) -> PresignedUpload:
        return PresignedUpload(
            upload_url=self._build_url("put", object_key, expires_seconds),
            object_key=object_key,
            expires_in_seconds=expires_seconds,
        )

    async def create_presigned_download(
        self,
        object_key: str,
        expires_seconds: int = 300,
    ) -> str:
        return self._build_url("get", object_key, expires_seconds)

    async def put_bytes(
        self,
        object_key: str,
        data: bytes,
        content_type: str,
    ) -> str:
        await asyncio.to_thread(self._write_sync, object_key, data)
        return object_key

    async def read_bytes(self, object_key: str) -> bytes | None:
        return await asyncio.to_thread(self._read_sync, object_key)
