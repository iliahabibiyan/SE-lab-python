import json
import logging
import os
import random
import time
from typing import Protocol

import httpx

logger = logging.getLogger("labbank")

MAX_ATTEMPTS = 3
RETRY_STATUSES = {429, 502, 503, 504}  # a temporary problem of S2; every other 4xx means the request itself is wrong
# S2 understood the request and refuses it: repeating it can not help. 401 and 403 are not here (a wrong token is
# repaired in the settings), and 404 means that S2 does not know the account yet.
PERMANENT_STATUSES = {400, 409, 413, 422}


class S2Unavailable(Exception):
    """S2 did not answer in time, answered with an error, or its address is not configured."""

    def __init__(self, message: str, timed_out: bool = False, status: int | None = None):
        super().__init__(message)
        self.timed_out = timed_out
        self.status = status  # of the last answer; None when there was no answer

    @property
    def http_status(self) -> int:
        """The answer S1 gives when it must pass this failure on: 504 UPSTREAM_TIMEOUT or 503 SERVICE_UNAVAILABLE."""
        return 504 if self.timed_out else 503


class S2Rejected(S2Unavailable):
    """S2 refused the request for good (PERMANENT_STATUSES)."""


class S2Client(Protocol):
    """What S1 tells S2 (Ledger). Tests use a fake with the same methods."""

    def account_created(self, account_id: str, correlation_id: str | None = None) -> None: ...

    def account_status_changed(self, account_id: str, active: bool, correlation_id: str | None = None) -> None: ...


# One client for the whole process. It keeps the connections to S2 open, and making a new one for every try costs
# seconds on some machines, outside the timeouts. trust_env=False: S2 is a neighbour in the same network, no proxy
# that is set on the machine is asked.
_http = httpx.Client(trust_env=False)


def _pause(seconds: float) -> None:
    time.sleep(seconds)  # a function of its own, so that the tests can skip the waiting


class HttpS2Client:
    """Calls S2 (contracts: account created, account status changed). The address comes from S2_BASE_URL.

    Policy (docs/resilience.md): one try takes at most LEDGER_TIMEOUT_MS, all tries together at most LEDGER_TOTAL_MS,
    at most 3 tries, only a temporary problem is tried again, with a random wait that doubles
    (up to 200 ms, then 400 ms).

    Every call carries the service token of S1 (S1_TO_S2_SERVICE_TOKEN) as `Authorization: Bearer`. S2 answers 401
    without it, when its service authentication is on. The token is never logged.
    """

    def __init__(self, base_url: str | None, timeout: float | None = None, total: float | None = None):
        self.base_url = (base_url or "").rstrip("/")
        self.token = os.getenv("S1_TO_S2_SERVICE_TOKEN", "").strip()  # empty: a stub without authentication
        self.timeout = timeout if timeout is not None else int(os.getenv("LEDGER_TIMEOUT_MS", "1000")) / 1000
        self.total = total if total is not None else int(os.getenv("LEDGER_TOTAL_MS", "4000")) / 1000

    def account_created(self, account_id: str, correlation_id: str | None = None) -> None:
        # POST is tried again only because S2 accepts the key; it is made once and is the same in every try
        headers = {"Idempotency-Key": account_id}
        self._send("POST", "/api/v1/accounts", {"account_id": account_id}, headers, correlation_id)

    def account_status_changed(self, account_id: str, active: bool, correlation_id: str | None = None) -> None:
        # the body is an absolute value, so sending it twice is harmless
        self._send("PATCH", f"/api/v1/accounts/{account_id}/status", {"active": active}, {}, correlation_id)

    def _send(self, method: str, path: str, body: dict, headers: dict, correlation_id: str | None) -> None:
        if not self.base_url:
            raise S2Unavailable("S2_BASE_URL is not set")
        headers = dict(headers)
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if correlation_id:
            headers["X-Correlation-ID"] = correlation_id
        target = f"S2 {method} {path}"
        started = time.monotonic()
        result = "no attempt"
        status = None
        attempt = 0
        while attempt < MAX_ATTEMPTS:
            time_left = self.total - (time.monotonic() - started)
            if time_left <= 0:
                break
            attempt += 1
            retry = True
            status = None
            try:
                response = _http.request(
                    method, f"{self.base_url}{path}", json=body, headers=headers, timeout=min(self.timeout, time_left)
                )
                status = response.status_code
                result = str(status)
                retry = response.status_code in RETRY_STATUSES
                done = response.status_code in (200, 201, 204)
            except httpx.TimeoutException:
                result, done = "timeout", False
            except httpx.TransportError:  # refused or reset connection
                result, done = "connection_error", False
            except Exception as error:  # a bad address and the like: trying again does not help
                result, done, retry = type(error).__name__, False, False
            self._log(target, attempt, result, correlation_id)
            if done:
                return
            if not retry or attempt == MAX_ATTEMPTS:
                break
            _pause(random.uniform(0, 0.2 * 2 ** (attempt - 1)))
        error_type = S2Rejected if status in PERMANENT_STATUSES else S2Unavailable
        message = f"{target} failed after {attempt} attempt(s): {result}"
        raise error_type(message, timed_out=result == "timeout", status=status)

    @staticmethod
    def _log(target: str, attempt: int, result: str, correlation_id: str | None) -> None:
        logger.info(
            json.dumps(
                {
                    "level": "INFO",
                    "service": "S1-ACC",
                    "event": "outbound_call",
                    "target": target,
                    "attempt": attempt,
                    "result": result,
                    "correlation_id": correlation_id,
                }
            )
        )


def get_s2_client() -> S2Client:
    """FastAPI dependency; tests replace it with a fake (app.dependency_overrides)."""
    return HttpS2Client(os.getenv("S2_BASE_URL"))
