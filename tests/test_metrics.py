import uuid

from fastapi import FastAPI
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from app.errors import register_error_handlers
from app.metrics import MetricsMiddleware


def count(method: str, route: str, status: str) -> float:
    """How many requests with these labels were measured so far (the registry lives as long as the process)."""
    labels = {"method": method, "route": route, "status": status}
    return REGISTRY.get_sample_value("http_request_duration_seconds_count", labels) or 0.0


def test_metrics_endpoint_speaks_the_prometheus_format(client):
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "# TYPE http_request_duration_seconds histogram" in response.text


def test_the_requirement_of_100_ms_is_a_bucket(client):
    client.get("/health")
    assert 'le="0.1"' in client.get("/metrics").text


def test_a_request_is_counted_with_the_route_pattern_and_not_with_the_real_path(client):
    account_id = str(uuid.uuid4())
    before = count("GET", "/api/v1/accounts/{account_id}", "401")

    assert client.get(f"/api/v1/accounts/{account_id}").status_code == 401  # no token

    assert count("GET", "/api/v1/accounts/{account_id}", "401") == before + 1
    assert account_id not in client.get("/metrics").text  # an id in a label would be a new time series per id


def test_every_path_without_a_route_is_one_series_called_unmatched(client):
    before = count("GET", "unmatched", "404")

    client.get("/api/v1/nothing-one")
    client.get("/api/v1/nothing-two")

    assert count("GET", "unmatched", "404") == before + 2
    assert "nothing-one" not in client.get("/metrics").text


def test_the_metrics_endpoint_does_not_measure_itself(client):
    before = count("GET", "/metrics", "200")
    client.get("/metrics")
    assert count("GET", "/metrics", "200") == before


def test_an_unexpected_error_is_counted_as_500():
    app = FastAPI()
    app.add_middleware(MetricsMiddleware)
    register_error_handlers(app)

    @app.get("/boom")
    def boom():
        raise RuntimeError("unexpected")

    before = count("GET", "/boom", "500")
    TestClient(app, raise_server_exceptions=False).get("/boom")
    assert count("GET", "/boom", "500") == before + 1
