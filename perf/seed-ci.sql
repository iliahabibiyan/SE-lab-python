-- The data of the CI job (session 11): the same as seed.sql, with 5 000 users and 10 000 accounts.
-- CI reads both files in one stream, so that the data cannot differ from the real test:
--   cat perf/seed-ci.sql perf/seed.sql | docker compose exec -T db psql -U labbank -d s1_accounts -v ON_ERROR_STOP=1
\set users 5000
