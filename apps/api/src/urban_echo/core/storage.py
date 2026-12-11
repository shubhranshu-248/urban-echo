"""Evidence file storage behind one small interface.

Production uses a *private* Vercel Blob store: files are never publicly listable, and
the API streams them only after checking the evidence is visible (report 13.1:
"private buckets and signed access").
"""

from pathlib import Path
from typing import Any, Protocol

from urban_echo.core.config import get_settings


class Storage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> str:
        """Store bytes and return the key to read them back."""
        ...

    def get(self, key: str) -> bytes: ...


class LocalStorage:
    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if self.root not in path.parents:
            raise ValueError("Invalid storage key")
        return path

    def put(self, key: str, data: bytes, content_type: str) -> str:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return key

    def get(self, key: str) -> bytes:
        return self._path(key).read_bytes()


class BlobStorage:
    """Private Vercel Blob store. Imported lazily so local dev needs no credentials."""

    def put(self, key: str, data: bytes, content_type: str) -> str:
        from vercel.blob import sync as blob

        result = blob.put_blob(
            key, data, access="private", content_type=content_type, add_random_suffix=True
        )
        return str(result.pathname)

    def get(self, key: str) -> bytes:
        from vercel.blob import sync as blob

        return bytes(blob.get_blob(key, access="private").body)


def get_storage() -> Storage:
    s = get_settings()
    if s.storage_backend == "blob":
        return BlobStorage()
    return LocalStorage(s.media_dir)


class VercelHeadersMiddleware:
    """Expose each request's headers to the Vercel SDK.

    New Blob stores authenticate with OIDC (BLOB_STORE_ID plus the per-request
    ``x-vercel-oidc-token`` header) instead of a BLOB_READ_WRITE_TOKEN. The SDK reads
    that header from a context variable, so set it before the endpoint runs.
    """

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "http" and get_settings().storage_backend == "blob":
            from vercel.headers import headers_from_asgi_scope, set_headers

            set_headers(headers_from_asgi_scope(scope))
        await self.app(scope, receive, send)
