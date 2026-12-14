"""Shared limits and privacy defaults for both FastAPI entry points."""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.datastructures import MutableHeaders
from starlette.responses import JSONResponse

MAX_BODY_BYTES = 256 * 1024


class ApiPrivacy:
    def __init__(self, app):
        self.app = app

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


def protect_api(app: FastAPI):
    app.add_middleware(ApiPrivacy)
    app.add_exception_handler(RequestValidationError, invalid_input)
