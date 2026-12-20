"""
Local-storage endpoints behind presigned URLs (dev/test only; mounted when
STORAGE_BACKEND=local). The URL's signed token is the authorisation: it names
the operation, the key, a size cap and an expiry.
"""

from fastapi import APIRouter, Request, Response

from app.core.problems import Problem
from app.storage import LocalStorage, StorageError, get_storage

router = APIRouter(prefix="/storage/local", tags=["system"], include_in_schema=False)


def _backend() -> LocalStorage:
    storage = get_storage()
    assert isinstance(storage, LocalStorage)
    return storage


@router.put("/{token}")
async def put_object(token: str, request: Request) -> Response:
    storage = _backend()
    try:
        claim = storage.verify(token)
    except StorageError:
        raise Problem(403, "auth.token_invalid", "This upload link is invalid or has expired.")
    if claim["op"] not in ("put", "part"):
        raise Problem(403, "auth.token_invalid", "This link does not allow uploads.")
    buf = bytearray()
    async for chunk in request.stream():
        buf.extend(chunk)
        if len(buf) > int(claim["max"]):
            raise Problem(413, "upload.too_large", "The file is larger than allowed.")
    if claim["op"] == "part":
        etag = storage.write_part(claim["key"], claim["uid"], int(claim["n"]), bytes(buf))
        return Response(status_code=200, headers={"ETag": f'"{etag}"'})
    storage.put_bytes(claim["key"], bytes(buf), claim.get("ct") or "application/octet-stream")
    return Response(status_code=200)


@router.get("/{token}")
async def get_object(token: str) -> Response:
    storage = _backend()
    try:
        claim = storage.verify(token)
        if claim["op"] != "get":
            raise StorageError("wrong op")
        data = storage.get_bytes(claim["key"])
    except StorageError:
        raise Problem(404, "resource.not_found", "This download link is invalid or has expired.")
    headers = {}
    if claim.get("fn"):
        headers["Content-Disposition"] = f'attachment; filename="{claim["fn"]}"'
    return Response(content=data, media_type="application/octet-stream", headers=headers)
