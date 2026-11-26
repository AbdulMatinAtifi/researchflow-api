"""Limit the bytes read from HTTP write request bodies."""

from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MAX_BODY_BYTES = 512 * 1024


class BodyLimitMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["method"] in {
            "GET",
            "HEAD",
            "OPTIONS",
            "DELETE",
        }:
            await self.app(scope, receive, send)
            return

        rejection = JSONResponse(
            {"detail": "Request body exceeds 512 KiB."}, status_code=413
        )
        length = Headers(scope=scope).get("content-length", "").lstrip("0")
        if (
            length.isascii()
            and length.isdecimal()
            and (len(length) > len(str(MAX_BODY_BYTES)) or int(length) > MAX_BODY_BYTES)
        ):
            await rejection(scope, receive, send)
            return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(body) + len(chunk) > MAX_BODY_BYTES:
                await rejection(scope, receive, send)
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        replay: Message | None = {"type": "http.request", "body": bytes(body)}
        body.clear()

        async def receive_body() -> Message:
            nonlocal replay
            if replay is None:
                return await receive()
            message, replay = replay, None
            return message

        await self.app(scope, receive_body, send)
