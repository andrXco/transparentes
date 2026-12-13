"""Serve the compiled React bundle from the API origin with strict security headers (D7)."""

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# Paths owned by the API. The SPA fallback never answers them with index.html.
API_PREFIXES = ("/v1", "/health", "/openapi.json", "/docs", "/redoc")
# FastAPI's interactive docs load their assets from a CDN, so they keep the default policy.
DOCS_PREFIXES = ("/docs", "/redoc")

CONTENT_SECURITY_POLICY = "; ".join((
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data: blob:",
    "font-src 'self'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
))
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
}


def owned_by_api(path: str) -> bool:
    return any(path == prefix or path.startswith(prefix + "/") for prefix in API_PREFIXES)


class SecurityHeaders:
    """Pure ASGI middleware, so streaming and file responses keep working."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        docs = any(path == prefix or path.startswith(prefix + "/") for prefix in DOCS_PREFIXES)

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                present = {name.lower() for name, _ in headers}
                extra = dict(SECURITY_HEADERS)
                if not docs:
                    extra["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
                headers += [(name.lower().encode(), value.encode()) for name, value in extra.items()
                            if name.lower().encode() not in present]
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)


def install_frontend(api: FastAPI, dist: Path) -> None:
    """Serve files from dist and fall back to index.html for client-side routes.

    Without a compiled bundle the service stays API-only, which keeps tests and
    backend-only deployments independent from the Node build.
    """
    api.add_middleware(SecurityHeaders)
    index = dist / "index.html"
    if not index.is_file():
        return
    root = dist.resolve()

    @api.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def frontend(path: str, request: Request):
        if owned_by_api(request.url.path):
            return JSONResponse(status_code=404, content={"error": {"code": "not_found"}})
        candidate = (root / path).resolve()
        if path and candidate.is_relative_to(root) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})
