"""ASGI request body limit edge cases."""

import pytest
from starlette.types import Message, Receive, Scope, Send

from app.core.body_limit import MAX_BODY_BYTES, BodyLimitMiddleware


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("method", "length", "message", "expected"),
    [
        ("PUT", b"", {"type": "http.request", "body": b"x" * MAX_BODY_BYTES}, 200),
        ("PUT", str(MAX_BODY_BYTES + 1).encode(), None, 413),
        ("PATCH", b"", {"type": "http.disconnect"}, None),
        ("GET", b"999999", {"type": "http.request", "body": b"x"}, 200),
        ("DELETE", b"999999", {"type": "http.request", "body": b"x"}, 200),
    ],
)
async def test_body_limit_edges(
    method: str, length: bytes, message: Message | None, expected: int | None
) -> None:
    incoming = [] if message is None else [message]
    events: list[Message] = []

    async def receive() -> Message:
        if message is None:
            pytest.fail("An oversized Content-Length must be rejected before reading")
        return incoming.pop(0) if incoming else {"type": "http.disconnect"}

    async def send(event: Message) -> None:
        events.append(event)

    async def downstream(scope: Scope, receive: Receive, send: Send) -> None:
        assert message is not None
        assert await receive() == message
        assert await receive() == {"type": "http.disconnect"}
        await send({"type": "http.response.start", "status": 200, "headers": []})

    scope = {"type": "http", "method": method, "headers": [(b"content-length", length)]}
    await BodyLimitMiddleware(downstream)(scope, receive, send)
    statuses = [
        event["status"] for event in events if event["type"] == "http.response.start"
    ]
    assert statuses == ([] if expected is None else [expected])
