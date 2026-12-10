"""CSRF defence for cookie-authenticated requests.

Browsers cannot add custom headers to cross-site form posts without a CORS
preflight, so requiring this header on every state-changing request blocks CSRF.
The web app's API client always sends it.
"""

from collections.abc import Awaitable, Callable

from fastapi import Request, Response
from fastapi.responses import JSONResponse

CSRF_HEADER = "x-requested-with"
CSRF_VALUE = "urban-echo"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


async def csrf_middleware(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    if request.method not in SAFE_METHODS and request.headers.get(CSRF_HEADER) != CSRF_VALUE:
        return JSONResponse(
            status_code=403,
            content={"detail": f"Missing {CSRF_HEADER} header."},
        )
    return await call_next(request)
