"""Bounded concurrency (session 11): at most `limit` requests are inside the application at the same time.

Why: FastAPI runs the steps of one request (open the Session, authenticate, the endpoint, close the Session) as separate
jobs in a pool of 40 threads. After the authentication query a request keeps its database connection and waits for a
thread for the next step, while all 40 threads belong to newer requests that wait for one of the 15 connections of the
pool. Nobody can go on: the service stops answering, and it does not recover by itself (docs/performance.md).

A request that is not yet inside has no thread and no connection, so it can wait without blocking anybody. When fewer
requests are inside than the pool has connections, a request inside never waits for a connection and the circle cannot
close. The default is 4: with 12 the service was slower at 600 requests per second than with 4
(docs/performance.md). A request that waits longer than `max_wait` seconds gets 503 and Retry-After,
instead of a wait without end.

/health, /ready and /metrics are not counted: an overloaded service must still be able to say that it is.
"""

import asyncio
from weakref import WeakKeyDictionary

from starlette.requests import Request
from starlette.types import ASGIApp, Receive, Scope, Send

from app.errors import problem_response
from app.metrics import REQUESTS_REJECTED

EXEMPT_PATHS = {"/health", "/ready", "/metrics"}


def check_limit_fits_the_pool(limit: int, pool_capacity: int) -> None:
    """Refuse a setting that brings the circle back: every request inside may hold one connection, and the service
    itself needs two more (the outbox relay and /ready)."""
    if limit < 1 or limit > pool_capacity - 2:
        raise ValueError(f"MAX_IN_FLIGHT must be 1 to {pool_capacity - 2} (the pool has {pool_capacity}), got {limit}")


class AdmissionControlMiddleware:
    def __init__(self, app: ASGIApp, limit: int, max_wait: float) -> None:
        self.app = app
        self.limit = limit
        self.max_wait = max_wait
        # One semaphore for each event loop. The service has one loop, so for it this is one limit for all requests.
        # The tests make a new loop for every request (TestClient), and a semaphore that has waited in one loop cannot
        # be used in another ("bound to a different event loop").
        self.slots_of_loop: WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore] = WeakKeyDictionary()

    def slots_for_this_loop(self) -> asyncio.Semaphore:
        loop = asyncio.get_running_loop()
        slots = self.slots_of_loop.get(loop)
        if slots is None:
            slots = self.slots_of_loop.setdefault(loop, asyncio.Semaphore(self.limit))
        return slots

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] in EXEMPT_PATHS:
            await self.app(scope, receive, send)
            return

        slots = self.slots_for_this_loop()
        try:
            await asyncio.wait_for(slots.acquire(), self.max_wait)
        except TimeoutError:
            REQUESTS_REJECTED.inc()
            scope["metrics_route"] = "rejected"  # the router never saw this request: name it for the metrics
            response = problem_response(
                Request(scope),
                503,
                "SERVICE_UNAVAILABLE",
                "Service unavailable",
                "The service is full. Try again in a moment.",
                headers={"Retry-After": "1"},
            )
            await response(scope, receive, send)
            return

        try:
            await self.app(scope, receive, send)
        finally:
            slots.release()
