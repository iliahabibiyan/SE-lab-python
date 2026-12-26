import json
import logging
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.clients.s2_client import HttpS2Client, S2Unavailable

ACCOUNT_ID = "0192a7e4-6b1d-7c3e-9a41-2f5d8e0b7c11"


class Handler(BaseHTTPRequestHandler):
    def _answer(self):
        self.rfile.read(int(self.headers.get("Content-Length", 0)))
        headers = {name.lower(): value for name, value in self.headers.items()}
        self.server.requests.append((self.command, self.path, headers))
        answer = self.server.answers.pop(0) if self.server.answers else 204
        if answer == "slow":  # S2 answers only after 3 seconds
            time.sleep(3)
            answer = 204
        self.send_response(answer)
        self.send_header("Content-Length", "0")
        self.end_headers()

    do_POST = do_PATCH = _answer

    def log_message(self, *args):  # no noise in the test output
        pass


class FakeS2(ThreadingHTTPServer):
    """A small S2 for the tests: it counts the requests and answers as the test says (a status code or "slow")."""

    daemon_threads = True

    def __init__(self, answers):
        super().__init__(("127.0.0.1", 0), Handler)
        self.answers = list(answers)
        self.requests = []  # (method, path, lower case headers)


@pytest.fixture
def start_s2():
    servers = []

    def start(answers):
        server = FakeS2(answers)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return server

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def client_for(server, timeout=0.3, total=3.0) -> HttpS2Client:
    return HttpS2Client(f"http://127.0.0.1:{server.server_port}", timeout=timeout, total=total)


def test_a_slow_s2_is_given_up_in_time_with_a_timeout(start_s2):
    server = start_s2(["slow"] * 5)
    started = time.monotonic()
    with pytest.raises(S2Unavailable) as error:
        client_for(server).account_created(ACCOUNT_ID, "corr-1")
    assert time.monotonic() - started < 3.0  # S2 needs 3 seconds, S1 does not wait for it
    assert error.value.timed_out
    assert error.value.http_status == 504  # UPSTREAM_TIMEOUT
    assert len(server.requests) == 3  # three tries, not more


def test_s2_that_answers_503_is_tried_three_times_and_reported_as_unavailable(start_s2):
    server = start_s2([503] * 5)
    with pytest.raises(S2Unavailable) as error:
        client_for(server).account_created(ACCOUNT_ID)
    assert not error.value.timed_out
    assert error.value.http_status == 503  # SERVICE_UNAVAILABLE
    assert len(server.requests) == 3


def test_a_temporary_problem_that_goes_away_is_not_seen(start_s2):
    server = start_s2([503, 502, 204])
    client_for(server).account_status_changed(ACCOUNT_ID, False, "corr-2")
    assert len(server.requests) == 3


def test_a_wrong_request_is_not_tried_again(start_s2):
    server = start_s2([400, 204])
    with pytest.raises(S2Unavailable):
        client_for(server).account_created(ACCOUNT_ID)
    assert len(server.requests) == 1


def test_the_key_and_the_correlation_id_are_the_same_in_every_try(start_s2):
    server = start_s2([503, 503, 204])
    client_for(server).account_created(ACCOUNT_ID, "corr-3")
    assert {request[2]["idempotency-key"] for request in server.requests} == {ACCOUNT_ID}
    assert {request[2]["x-correlation-id"] for request in server.requests} == {"corr-3"}


def test_every_try_is_logged_with_the_correlation_id(start_s2, caplog):
    caplog.set_level(logging.INFO, logger="labbank")
    server = start_s2([503, 204])
    client_for(server).account_created(ACCOUNT_ID, "corr-4")
    lines = [json.loads(r.getMessage()) for r in caplog.records if '"outbound_call"' in r.getMessage()]
    assert [(line["attempt"], line["result"], line["correlation_id"]) for line in lines] == [
        (1, "503", "corr-4"),
        (2, "204", "corr-4"),
    ]


def test_the_total_time_of_all_tries_is_limited(start_s2):
    server = start_s2(["slow"] * 5)
    started = time.monotonic()
    with pytest.raises(S2Unavailable):
        client_for(server, timeout=1.0, total=0.5).account_created(ACCOUNT_ID)  # one try is cut to the time left
    assert time.monotonic() - started < 1.0


def test_a_closed_port_is_tried_three_times(start_s2, caplog):
    caplog.set_level(logging.INFO, logger="labbank")
    server = start_s2([])
    # Linux refuses a closed port at once, Windows only after about 2 seconds: give each try enough time to be refused
    client = client_for(server, timeout=5.0, total=20.0)
    server.shutdown()
    server.server_close()  # nobody listens on the port now
    with pytest.raises(S2Unavailable) as error:
        client.account_created(ACCOUNT_ID)
    assert error.value.http_status == 503
    assert len([r for r in caplog.records if '"connection_error"' in r.getMessage()]) == 3


def test_the_service_token_is_sent_with_both_calls(start_s2, monkeypatch, caplog):
    monkeypatch.setenv("S1_TO_S2_SERVICE_TOKEN", "test-token-for-s2")
    caplog.set_level(logging.INFO, logger="labbank")
    server = start_s2([])
    client = client_for(server)

    client.account_created(ACCOUNT_ID)
    client.account_status_changed(ACCOUNT_ID, False)

    sent = [headers.get("authorization") for _, _, headers in server.requests]
    assert sent == ["Bearer test-token-for-s2"] * 2
    assert "test-token-for-s2" not in caplog.text  # a secret never goes to the log


def test_without_a_token_no_authorization_header_is_sent(start_s2, monkeypatch):
    monkeypatch.delenv("S1_TO_S2_SERVICE_TOKEN", raising=False)
    server = start_s2([])

    client_for(server).account_created(ACCOUNT_ID)

    assert "authorization" not in server.requests[0][2]
