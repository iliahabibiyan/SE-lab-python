"""At most MAX_BODY_BYTES of a request body are read; a bigger one is 413 (session 12).

The largest request of S1 is a registration of a few hundred bytes. nginx in front of the service has its own, higher
limit; this one also protects the service when it is called directly.
"""

import os

from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.errors import problem_response

MAX_BODY_BYTES = int(os.getenv("MAX_BODY_BYTES") or 64 * 1024)


class BodyLimitMiddleware:
    def __init__(self, app: ASGIApp, limit: int = MAX_BODY_BYTES) -> None:
        self.app = app
        self.limit = limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        declared = dict(scope["headers"]).get(b"content-length", b"")
        if declared.isdigit() and int(declared) > self.limit:
            await self._refuse(scope, receive, send)
            return

        # a body without Content-Length (chunked) can be of any size: count it while it is read
        body = bytearray()
        more = True
        while more:
            message = await receive()
            if message["type"] != "http.request":  # the client went away
                break
            body += message.get("body", b"")
            if len(body) > self.limit:
                await self._refuse(scope, receive, send)
                return
            more = message.get("more_body", False)

        replayed = False

        async def replay() -> Message:
            nonlocal replayed
            if not replayed:
                replayed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)

    async def _refuse(self, scope: Scope, receive: Receive, send: Send) -> None:
        response = problem_response(
            Request(scope),
            413,
            "PAYLOAD_TOO_LARGE",
            "Payload too large",
            f"The body of the request is larger than {self.limit} bytes",
        )
        await response(scope, receive, send)
