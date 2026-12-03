# Resilience of S1 (Customer & Account Management)

## Calls S1 makes to other services
| Target | Timeout | Retry | Why repeating is safe | Final failure | Place in code | Test |
| --- | --- | --- | --- | --- | --- | --- |
| S2 `POST /api/v1/accounts` (an account was created) | `LEDGER_TIMEOUT_MS` per try (default 1000), `LEDGER_TOTAL_MS` for all tries (default 4000) | At most 3 tries; only timeout, connection error, 429, 502, 503, 504; random wait up to 200 ms, then up to 400 ms; never another 4xx | The body carries `Idempotency-Key` = the id of the account; it is made once and is the same in every try, so S2 does the work once | Logged as `s2_unavailable`; the account is already saved, so S1 still answers `201` (S2 is not vital for opening an account). `S2Unavailable.http_status` is 504 `UPSTREAM_TIMEOUT` after a timeout and 503 `SERVICE_UNAVAILABLE` otherwise, for a caller that wants to pass the failure on | `app/clients/s2_client.py` (`HttpS2Client._send`), caller `create_account` in `app/routers/accounts.py` | `tests/test_s2_resilience.py`, `tests/test_account_created_notification.py` |
| S2 `PATCH /api/v1/accounts/{id}/status` (the status of an account changed) | the same | the same | The body is an absolute value (`{"active": true}`), so sending it twice gives the same state | Logged as `s2_unavailable`; the new status stays saved and S1 answers `200` | `app/clients/s2_client.py`, caller `set_account_status` in `app/routers/accounts.py` | `tests/test_s2_resilience.py`, `tests/test_account_status.py` |
| S6 open exceptions of an account (Should in the project document) | not implemented | not implemented | not implemented | not implemented | not implemented | not implemented |

Every try writes one JSON log line (`event: outbound_call`) with the target, the number of the try, the result and `correlation_id`.

## What a timeout means
After a timeout S1 does not know whether S2 got the call. S1 never undoes a change it has saved because of that. Repeating the call is harmless (same key, or an absolute value), so a later call, or the events (next guide), put S2 right.