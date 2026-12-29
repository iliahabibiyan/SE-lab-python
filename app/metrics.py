"""RED metrics for Prometheus (session 11): the rate, the errors and the duration of the requests.

All three come from ONE histogram with the labels method, route and status:
  rate     = how fast http_request_duration_seconds_count grows,
  errors   = the same count with status 5xx,
  duration = histogram_quantile over http_request_duration_seconds_bucket.

The service runs with ONE uvicorn worker, so one process has all the numbers.
With --workers 2 or more every worker would
count alone and the graphs would jump: then PROMETHEUS_MULTIPROC_DIR is needed (see docs/performance.md).
"""

import time

from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# 0.1 is a bucket because the requirement of S1 is "p95 below 100 ms" (ACC-NFR-01). Without a bucket at the requirement,
# a p95 that falls between two buckets is only a guess.
BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.15, 0.2, 0.3, 0.5, 0.75, 1.0, 2.0, 5.0)

REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "Duration of the HTTP requests of S1",
    ["method", "route", "status"],
    buckets=BUCKETS,
)

S2_REJECTED = Counter(
    "s2_rejected_total",
    "Changes that S2 refused for good; they stay in s2_pending with their error (app/s2_sync.py)",
)

REQUESTS_REJECTED = Counter(
    "http_requests_rejected_total",
    "Requests answered with 503 because too many requests were inside the service (app/admission.py)",
)


class MetricsMiddleware:
    """Measures every HTTP request except /metrics itself.

    The route label is the PATTERN of the path (/api/v1/accounts/{account_id}), never the real path: with the real path
    every id would make a new time series. A path that matches no route is one series called "unmatched".
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope["path"] == "/metrics":
            await self.app(scope, receive, send)
            return

        started = time.perf_counter()
        status = 500  # stays 500 when the application raises before it has answered

        async def send_and_remember_status(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, send_and_remember_status)
        finally:
            route = scope.get("route")  # the router puts the matched route into the scope
            label = scope.get("metrics_route") or (route.path if route is not None else "unmatched")
            REQUEST_DURATION.labels(scope["method"], label, str(status)).observe(time.perf_counter() - started)


def metrics_response() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
