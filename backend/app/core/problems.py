"""
RFC 9457 problem responses for /v1 (docs/04 §1, §3).

Raise `Problem(status, code, detail)` anywhere in a /v1 handler; the
registered handler renders `application/problem+json` with the request id.
`detail` is always a fixed, human-written sentence — never exception text.
"""

from __future__ import annotations

from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import current_request_id

TITLES = {
    400: "Bad request", 401: "Unauthorized", 403: "Forbidden", 404: "Not found", 409: "Conflict",
    413: "Payload too large", 422: "Validation failed", 429: "Too many requests",
    500: "Internal server error", 503: "Service unavailable",
}


class Problem(Exception):
    def __init__(
        self,
        status: int,
        code: str,
        detail: str | None = None,
        *,
        errors: list[dict[str, str]] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(code)
        self.status = status
        self.code = code
        self.detail = detail
        self.errors = errors
        self.headers = headers or {}


def problem_body(request: Request, status: int, code: str, detail: str | None,
                 errors: list[dict[str, str]] | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "type": f"https://docs.trustara.app/errors/{code}",
        "title": TITLES.get(status, "Error"),
        "status": status,
        "code": code,
        "instance": request.url.path,
        "request_id": current_request_id() or "",
    }
    if detail:
        body["detail"] = detail
    if errors:
        body["errors"] = errors
    return body


def problem_response(request: Request, exc: Problem) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status,
        content=problem_body(request, exc.status, exc.code, exc.detail, exc.errors),
        media_type="application/problem+json",
        headers=exc.headers,
    )


async def problem_handler(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, Problem)
    return problem_response(request, exc)


def validation_problem(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = []
    for err in exc.errors():
        loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path", "header")]
        errors.append({"field": ".".join(loc), "message": str(err.get("msg", "invalid value"))})
    return JSONResponse(
        status_code=422,
        content=problem_body(request, 422, "validation.failed", "The request is invalid.", errors),
        media_type="application/problem+json",
    )
