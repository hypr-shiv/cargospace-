import mimetypes
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status

from app.integrations.base import ObjectStorage
from app.integrations.factory import get_object_storage
from app.integrations.storage.local import LocalDiskObjectStorage

router = APIRouter(prefix="/storage/local", tags=["Local Object Storage"])


def _require_local_storage(storage: ObjectStorage) -> LocalDiskObjectStorage:
    if not isinstance(storage, LocalDiskObjectStorage):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Local storage endpoint disabled",
        )
    return storage


@router.put("/{object_key:path}")
async def upload_local_object(
    object_key: str,
    request: Request,
    exp: Annotated[int, Query()],
    sig: Annotated[str, Query()],
    op: Annotated[str, Query()] = "put",
    storage: ObjectStorage = Depends(get_object_storage),  # noqa: B008
) -> dict[str, str]:
    local = _require_local_storage(storage)
    if op != "put" or not local.verify_signature("put", object_key, exp, sig):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or expired upload signature",
        )
    body = await request.body()
    await local.put_bytes(object_key, body, request.headers.get("Content-Type", ""))
    return {"status": "uploaded", "object_key": object_key}


@router.get("/{object_key:path}")
async def download_local_object(
    object_key: str,
    exp: Annotated[int, Query()],
    sig: Annotated[str, Query()],
    op: Annotated[str, Query()] = "get",
    storage: ObjectStorage = Depends(get_object_storage),  # noqa: B008
) -> Response:
    local = _require_local_storage(storage)
    if op != "get" or not local.verify_signature("get", object_key, exp, sig):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or expired download signature",
        )
    data = await local.read_bytes(object_key)
    if data is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Object not found")
    media_type, _ = mimetypes.guess_type(object_key)
    return Response(content=data, media_type=media_type or "application/octet-stream")
