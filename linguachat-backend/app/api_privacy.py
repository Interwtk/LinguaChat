"""Shared limits and privacy defaults for both FastAPI entry points."""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse

MAX_BODY_BYTES = 256 * 1024


def _reject_mutation(scope, trusted):
    headers = Headers(scope=scope)
    if any(len(headers.getlist(key)) > 1 for key in ("origin", "host", "sec-fetch-site", "content-type")):
        return 403
    origin = headers.get("origin")
    site = headers.get("sec-fetch-site")
    # Browsers set these headers. Non-browser requests still need normal auth.
    if origin is not None or site is not None:
        host = headers.get("host", "")
        same = host and origin == "https://" + host and site in (None, "same-origin")
        if not same and origin not in trusted:
            return 403
        if headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            return 415
    return None


class ApiPrivacy:
    def __init__(self, app, trusted):
        self.app = app
        self.trusted = trusted

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def private_send(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Cache-Control"] = "private, no-store"
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Referrer-Policy"] = "no-referrer"
                headers["X-Frame-Options"] = "DENY"
            await send(message)

        if scope["method"] not in {"GET", "HEAD", "OPTIONS"}:
            status = _reject_mutation(scope, self.trusted)
            if status:
                error = JSONResponse({"detail": "request_rejected"}, status_code=status)
                return await error(scope, receive, private_send)

        # Count actual bytes, including chunked requests. Never hand an
        # oversized body to a JSON parser, a verifier or the tutor.
        if scope["method"] in {"POST", "PUT", "PATCH"}:
            body = bytearray()
            while True:
                part = await receive()
                if part["type"] == "http.disconnect":
                    return
                chunk = part.get("body", b"")
                if len(body) + len(chunk) > MAX_BODY_BYTES:
                    error = JSONResponse({"detail": "request_too_large"}, status_code=413)
                    return await error(scope, receive, private_send)
                body.extend(chunk)
                if not part.get("more_body", False):
                    break

            delivered = False

            async def replay():
                nonlocal delivered
                if delivered:
                    return await receive()
                delivered = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}

            return await self.app(scope, replay, private_send)
        return await self.app(scope, receive, private_send)


async def invalid_input(_request: Request, _error: RequestValidationError):
    # Validation details can contain chat history, metadata and pass values.
    return JSONResponse({"detail": "invalid_request"}, status_code=422)


async def unavailable(_request: Request, _error: Exception):
    # Starlette renders unhandled exceptions outside user middleware.
    return JSONResponse({"detail": "request_failed"}, status_code=500, headers={
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer", "X-Frame-Options": "DENY",
    })


def protect_api(app: FastAPI, *, trusted=()):
    app.add_middleware(ApiPrivacy, trusted=frozenset(trusted))
    app.add_exception_handler(Exception, unavailable)
    app.add_exception_handler(RequestValidationError, invalid_input)
