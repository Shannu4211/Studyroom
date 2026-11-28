"""Small ASGI middlewares: a request size limit and a security header."""
import json

MAX_BODY_BYTES = 1_000_000  # 1 MB. The biggest real request is a ~50 KB note.


class _TooLarge(Exception):
    pass


async def _send_json(send, status_code: int, detail: str) -> None:
    body = json.dumps({"detail": detail}).encode()
    await send(
        {
            "type": "http.response.start",
            "status": status_code,
            "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())],
        }
    )
    await send({"type": "http.response.body", "body": body})


class BodySizeLimit:
    """Refuse requests bigger than `max_bytes` with 413, before they fill the server's memory."""

    def __init__(self, app, max_bytes: int = MAX_BODY_BYTES):
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        message = f"The request is too large (max {self.max_bytes // 1_000_000} MB)"
        length = dict(scope.get("headers", [])).get(b"content-length")
        if length is not None and length.isdigit() and int(length) > self.max_bytes:
            return await _send_json(send, 413, message)

        received = 0

        async def limited_receive():
            # Also count the bytes as they arrive (a client can leave out Content-Length).
            nonlocal received
            msg = await receive()
            if msg["type"] == "http.request":
                received += len(msg.get("body", b""))
                if received > self.max_bytes:
                    raise _TooLarge()
            return msg

        try:
            await self.app(scope, limited_receive, send)
        except _TooLarge:
            await _send_json(send, 413, message)


class SecurityHeaders:
    """Tell browsers not to guess content types of API responses."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        async def send_with_headers(msg):
            if msg["type"] == "http.response.start":
                msg.setdefault("headers", [])
                msg["headers"] = list(msg["headers"]) + [(b"x-content-type-options", b"nosniff")]
            await send(msg)

        await self.app(scope, receive, send_with_headers)
