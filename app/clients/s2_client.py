import os
from typing import Protocol

import httpx


class S2Unavailable(Exception):
    """S2 did not answer in time, answered with an error, or its address is not configured."""


class S2Client(Protocol):
    """What S1 tells S2 (Ledger). Tests use a fake with the same methods."""

    def account_created(self, account_id: str, correlation_id: str | None = None) -> None: ...

    def account_status_changed(self, account_id: str, active: bool, correlation_id: str | None = None) -> None: ...


class HttpS2Client:
    """Calls S2 (contracts: account created, account status changed). The base URL comes from S2_BASE_URL."""

    def __init__(self, base_url: str | None, timeout: float = 2.0):
        self.base_url = (base_url or "").rstrip("/")
        self.timeout = timeout

    def account_created(self, account_id: str, correlation_id: str | None = None) -> None:
        headers = {"Idempotency-Key": account_id}  # a retry with the same key is harmless for S2
        self._send("POST", "/api/v1/accounts", {"account_id": account_id}, headers, correlation_id)

    def account_status_changed(self, account_id: str, active: bool, correlation_id: str | None = None) -> None:
        # the body is an absolute value, so sending it twice is harmless
        self._send("PATCH", f"/api/v1/accounts/{account_id}/status", {"active": active}, {}, correlation_id)

    def _send(self, method: str, path: str, body: dict, headers: dict, correlation_id: str | None) -> None:
        if not self.base_url:
            raise S2Unavailable("S2_BASE_URL is not set")
        headers = dict(headers)
        if correlation_id:
            headers["X-Correlation-ID"] = correlation_id
        try:
            response = httpx.request(method, f"{self.base_url}{path}", json=body, headers=headers, timeout=self.timeout)
        except Exception as error:  # timeout, refused connection, bad URL, ...: S2 is never vital for S1
            raise S2Unavailable(f"{type(error).__name__}: {error}") from error
        if response.status_code not in (200, 201, 204):
            raise S2Unavailable(f"S2 answered {response.status_code}")


def get_s2_client() -> S2Client:
    """FastAPI dependency; tests replace it with a fake (app.dependency_overrides)."""
    return HttpS2Client(os.getenv("S2_BASE_URL"))
