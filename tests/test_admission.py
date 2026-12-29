import asyncio

import httpx
import pytest
from fastapi import FastAPI
from prometheus_client import REGISTRY

from app.admission import AdmissionControlMiddleware, check_limit_fits_the_pool
from app.database import MAX_OVERFLOW
from app.metrics import MetricsMiddleware


@pytest.fixture
def anyio_backend():
    return "asyncio"


def make_app(limit: int, max_wait: float) -> FastAPI:
    app = FastAPI()
    app.add_middleware(AdmissionControlMiddleware, limit=limit, max_wait=max_wait)
    app.add_middleware(MetricsMiddleware)

    @app.get("/slow")
    async def slow():
        await asyncio.sleep(0.3)
        return {"ok": True}

    @app.get("/fast")
    async def fast():
        return {"ok": True}

    @app.get("/boom")
    async def boom():
        raise RuntimeError("unexpected")

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    return app


def client_for(app: FastAPI) -> httpx.AsyncClient:
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


def sample(name: str, labels: dict | None = None) -> float:
    return REGISTRY.get_sample_value(name, labels or {}) or 0.0


@pytest.mark.anyio
async def test_requests_over_the_limit_get_503_after_the_wait_and_are_counted():
    rejected_before = sample("http_requests_rejected_total")
    labels = {"method": "GET", "route": "rejected", "status": "503"}
    series_before = sample("http_request_duration_seconds_count", labels)

    async with client_for(make_app(limit=2, max_wait=0.05)) as client:
        responses = await asyncio.gather(*(client.get("/slow") for _ in range(5)))

    assert sorted(r.status_code for r in responses) == [200, 200, 503, 503, 503]
    refused = next(r for r in responses if r.status_code == 503)
    assert refused.headers["retry-after"] == "1"
    assert refused.headers["content-type"].startswith("application/problem+json")
    assert refused.json()["code"] == "SERVICE_UNAVAILABLE"
    assert sample("http_requests_rejected_total") == rejected_before + 3
    assert sample("http_request_duration_seconds_count", labels) == series_before + 3


@pytest.mark.anyio
async def test_a_request_waits_for_a_free_place_when_it_is_short():
    async with client_for(make_app(limit=1, max_wait=1.0)) as client:
        first = asyncio.create_task(client.get("/slow"))
        await asyncio.sleep(0.05)  # the first request holds the only place
        second = await client.get("/slow")  # waits about 0.25 s, then goes in
        assert (await first).status_code == 200
    assert second.status_code == 200


@pytest.mark.anyio
async def test_health_is_answered_even_when_the_service_is_full():
    async with client_for(make_app(limit=1, max_wait=0.05)) as client:
        busy = asyncio.create_task(client.get("/slow"))
        await asyncio.sleep(0.05)  # the only place is taken
        assert (await client.get("/health")).status_code == 200
        assert (await client.get("/fast")).status_code == 503  # not exempt
        assert (await busy).status_code == 200


@pytest.mark.anyio
async def test_the_place_is_given_back_when_the_request_fails():
    async with client_for(make_app(limit=1, max_wait=0.05)) as client:
        for _ in range(3):
            assert (await client.get("/boom")).status_code == 500
        assert (await client.get("/fast")).status_code == 200  # a lost place would give 503 here


def test_a_limit_that_brings_the_deadlock_back_is_refused():
    check_limit_fits_the_pool(12, 15)
    for limit in (0, 14, 15, 40):
        with pytest.raises(ValueError):
            check_limit_fits_the_pool(limit, 15)


def test_the_pool_keeps_all_its_connections_open():
    # a connection beyond the pool is made for one use and closed: 3303 of them in a minute (docs/performance.md)
    assert MAX_OVERFLOW == 0


def test_a_new_event_loop_gets_its_own_places():
    # TestClient makes a new event loop for every request: one semaphore for all of them failed with
    # "bound to a different event loop" as soon as a request had to wait (the tests with parallel requests)
    app = make_app(limit=1, max_wait=0.05)

    async def two_slow_requests():
        async with client_for(app) as client:
            responses = await asyncio.gather(client.get("/slow"), client.get("/slow"))
        return sorted(r.status_code for r in responses)

    assert asyncio.run(two_slow_requests()) == [200, 503]
    assert asyncio.run(two_slow_requests()) == [200, 503]


def test_logins_do_not_take_the_places_of_the_other_requests():
    async def scenario():
        release = asyncio.Event()
        started: list[str] = []

        async def app(scope, receive, send):
            started.append(scope["path"])
            if scope["path"] == "/api/v1/auth/login":
                await release.wait()  # a slow password check

        limited = AdmissionControlMiddleware(app, limit=1, max_wait=0.05, password_limit=1, password_max_wait=5)

        def request(method, path):
            return limited({"type": "http", "method": method, "path": path, "headers": []}, None, None)

        logins = [asyncio.create_task(request("POST", "/api/v1/auth/login")) for _ in range(3)]
        await asyncio.sleep(0.1)  # longer than the wait of the other requests: the logins are still queued
        await request("GET", "/api/v1/accounts")  # answered at once, although every login place is taken
        assert started == ["/api/v1/auth/login", "/api/v1/accounts"]
        release.set()
        await asyncio.gather(*logins)
        assert started.count("/api/v1/auth/login") == 3  # they waited and none was refused

    asyncio.run(scenario())


def test_a_refused_request_has_a_correlation_id_and_a_long_one_is_replaced(client):
    response = client.get("/api/v1/auth/me", headers={"X-Correlation-ID": "x" * 65})

    assert response.json()["correlation_id"] == response.headers["X-Correlation-ID"]
    assert len(response.headers["X-Correlation-ID"]) <= 64
