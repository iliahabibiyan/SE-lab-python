# Load test of S1 (session 11)

The requirement (ACC-NFR-01) and every result are in [`../docs/performance.md`](../docs/performance.md). This folder holds what is needed to repeat the test.

| File | What it is |
|---|---|
| `seed.sql` | 100 000 users and 200 000 accounts (`-v users=2000` for a small set). **Empties the tables first.** |
| `make_pairs.py` | the data file `data/pairs.tsv`: token of the owner, source Sheba, destination Sheba (not committed: it holds tokens) |
| `k6/transfer-check.js` | the k6 script: 50 requests per second, 3 minutes after 30 seconds of warm-up |
| `run.sh` | runs a script N times inside the Compose network and prints the median |
| `results/` | the result of every run as JSON (committed, except `smoke-*`) |

## Run it (from the root of the repository)

```bash
docker compose down -v && docker compose up --build -d          # a clean start
docker compose exec -T db psql -U labbank -d s1_accounts -v ON_ERROR_STOP=1 < perf/seed.sql
mkdir -p perf/data
docker compose run --rm -T -e PYTHONPATH=/app -e ACCESS_TOKEN_MINUTES=480 -v "$PWD/perf:/perf:ro" \
    s1 python /perf/make_pairs.py 5000 > perf/data/pairs.tsv
bash perf/run.sh k6/transfer-check.js 3 -e NAME=baseline -e BASE_URL=http://s1:8081/api/v1 -e RATE=50 -e P95_MS=100
```

The tokens in `pairs.tsv` live 8 hours: make the file again on the next day.

## Above the capacity of the service

At a rate the service cannot carry, it can stop answering and stay that way (see `docs/performance.md`). Then give `run.sh` a reset, so every run starts clean:

```bash
RESET_CMD="docker compose restart s1" bash perf/run.sh k6/transfer-check.js 3 -e NAME=baseline-600 -e BASE_URL=http://s1:8081/api/v1 -e RATE=600 -e P95_MS=100
```

## Profile with py-spy

The `s1` container may use ptrace (`cap_add: SYS_PTRACE` in `compose.yaml`). py-spy is not in the image; install it in the running container (it stays until the container is made again, `restart` keeps it):

```bash
docker compose exec -u root s1 pip install py-spy
docker compose exec -u root s1 py-spy dump --pid 1                         # the stack of every thread, right now
docker compose exec -u root s1 py-spy record --pid 1 -d 30 -f flamegraph -o /tmp/profile.svg
docker compose cp s1:/tmp/profile.svg docs/perf/profile-before.svg
```
