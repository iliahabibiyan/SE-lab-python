-- Test data for the load test (session 11): by default 100 000 users and 200 000 accounts (two for each user).
--
--   docker compose exec -T db psql -U labbank -d s1_accounts -v ON_ERROR_STOP=1 < perf/seed.sql
--   ... -v users=2000 < perf/seed.sql          (a small set, for the CI job)
--
-- WARNING: it EMPTIES the tables users, accounts, idempotency_keys and outbox first. Use it only on the local test
-- database, never on data you want to keep. It can be run again at any time: it always ends with the same data.
\if :{?users}
\else
  \set users 100000
\endif

-- the statistics of the queries, for the profile of session 11 (needs shared_preload_libraries in compose.yaml)
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

TRUNCATE TABLE outbox, idempotency_keys, accounts, users;

-- users: national codes 2000000001, 2000000002, ... (the demo users of the service are removed by the TRUNCATE above)
INSERT INTO users (id, national_code, name, birth_date, status, phone_number, address, postal_code,
                   password_hash, failed_login_attempts, role, token_version)
SELECT gen_random_uuid()::text,
       lpad((2000000000::bigint + i)::text, 10, '0'),
       'Perf User ' || i,
       DATE '1980-01-01' + (i % 9000),
       'ACTIVE',
       '09' || lpad((100000000 + i)::text, 9, '0'),
       'Perf Street ' || i,
       lpad((1000000000::bigint + i)::text, 10, '0'),
       NULL,            -- nobody logs in with these users: the tests make their tokens (perf/make_pairs.py)
       0,
       'USER',
       0
FROM generate_series(1, :users) AS i;

-- accounts: a real Sheba (IR + 2 check digits + 099 + 19 digit account number), the check digits as in app/iban.py:
-- 98 - (BBAN || '182700') mod 97
INSERT INTO accounts (id, user_id, sheba_number, status, account_type, transfer_limit, currency)
SELECT gen_random_uuid()::text,
       s.user_id,
       'IR' || lpad((98 - ((s.bban || '182700')::numeric % 97))::text, 2, '0') || s.bban,
       'ACTIVE',
       'CURRENT',
       50000000,
       'IRR'
FROM (
  SELECT u.id AS user_id,
         '099' || lpad((((u.national_code::bigint - 2000000000) * 2 + k - 1) + 1000000)::text, 19, '0') AS bban
  FROM users u
  CROSS JOIN generate_series(1, 2) AS k
) AS s;

ANALYZE users;
ANALYZE accounts;

-- the statistics must show the test only, not this script (skipped when the library is not preloaded, for example in CI)
DO $$
BEGIN
  IF current_setting('shared_preload_libraries') LIKE '%pg_stat_statements%' THEN
    PERFORM pg_stat_statements_reset();
  END IF;
END $$;

SELECT (SELECT count(*) FROM users)    AS users,
       (SELECT count(*) FROM accounts) AS accounts,
       (SELECT min(sheba_number) FROM accounts) AS first_sheba;
