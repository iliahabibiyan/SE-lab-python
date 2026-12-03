# Resilience of S1 (Customer & Account Management)

## Calls S1 makes to other services
| Target | Timeout | Retry | Why repeating is safe | Final failure | Place in code | Test |
| --- | --- | --- | --- | --- | --- | --- |
| S2 `POST /api/v1/accounts` (an account was created) | `LEDGER_TIMEOUT_MS` per try (default 1000), `LEDGER_TOTAL_MS` for all tries (default 4000) | At most 3 tries; only timeout, connection error, 429, 502, 503, 504; random wait up to 200 ms, then up to 400 ms; never another 4xx | The body carries `Idempotency-Key` = the id of the account; it is made once and is the same in every try, so S2 does the work once | Logged as `s2_unavailable`; the account is already saved, so S1 still answers `201` (S2 is not vital for opening an account). `S2Unavailable.http_status` is 504 `UPSTREAM_TIMEOUT` after a timeout and 503 `SERVICE_UNAVAILABLE` otherwise, for a caller that wants to pass the failure on | `app/clients/s2_client.py` (`HttpS2Client._send`), caller `create_account` in `app/routers/accounts.py` | `tests/test_s2_resilience.py`, `tests/test_account_created_notification.py` |
| S2 `PATCH /api/v1/accounts/{id}/status` (the status of an account changed) | the same | the same | The body is an absolute value (`{"active": true}`), so sending it twice gives the same state | Logged as `s2_unavailable`; the new status stays saved and S1 answers `200` | `app/clients/s2_client.py`, caller `set_account_status` in `app/routers/accounts.py` | `tests/test_s2_resilience.py`, `tests/test_account_status.py` |
| S6 open exceptions of an account (Should in the project document) | not implemented | not implemented | not implemented | not implemented | not implemented | not implemented |
| RabbitMQ, exchange `labbank.events` (the event `AccountStatusChanged`) | `RABBITMQ_TIMEOUT_MS` for connecting and for the confirm of the broker (default 2000) | The relay tries again every `OUTBOX_INTERVAL_SECONDS` (default 0.5 s) until the broker confirms, without a limit | Every event has an `event_id`, sent as `message_id`; a consumer that sees the same id twice ignores the second | The event stays in the table `outbox`; the request that caused it is not affected (the change and the event were saved by one commit) | `app/events.py` (`OutboxRelay.run_once`, `PikaPublisher`) | `tests/test_outbox.py` |

Every try writes one JSON log line (`event: outbound_call`) with the target, the number of the try, the result and `correlation_id`.

## What a timeout means
After a timeout S1 does not know whether S2 got the call. S1 never undoes a change it has saved because of that. Repeating the call is harmless (same key, or an absolute value), so a later call, or the events (next guide), put S2 right.

## Events (transactional outbox)
- When the status of an account changes, S1 writes the event `AccountStatusChanged` to the table `outbox` **in the same transaction** as the change. There is never a change without its event, and never an event without its change (`tests/test_outbox.py::test_the_change_and_the_event_are_saved_together_or_not_at_all`).
- A relay in the service (a thread, started when `RABBITMQ_URL` is set) sends the waiting events to RabbitMQ, oldest first, and marks them as sent only after the broker confirmed them. A crash between the confirm and the mark sends the event a second time, so delivery is at least once and consumers use `event_id` to recognise a repeat.
- Scenario "RabbitMQ is down": blocking an account still works, the event waits in `outbox`, and it is sent when the broker is back (`tests/test_outbox.py::test_a_broker_that_is_down_loses_nothing`).
- Without `RABBITMQ_URL` the events stay in the outbox.
- Messages are persistent (`delivery_mode` 2) and sent to the durable topic exchange `labbank.events` with the routing key `account.AccountStatusChanged`.