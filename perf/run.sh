#!/usr/bin/env bash
# Run a k6 script N times inside the Compose network of S1 and print the median.
#
#   bash perf/run.sh <script> [N] -e KEY=VALUE ...
#   bash perf/run.sh k6/transfer-check.js 3 -e NAME=baseline -e BASE_URL=http://s1:8081/api/v1 -e RATE=50 -e P95_MS=100
#
# Run it from the root of the repository (where compose.yaml is). The k6 service is in compose.yaml (profile perf).
# Results go to perf/results/<NAME>-<time>.json.
#
# RESET_CMD: a command that runs before EVERY run, so each run starts from the same state. A service that collapsed under
# load (session 11: the pool of database connections) does not recover by itself, and the next run would measure a dead
# service. After the command the script waits until /ready answers.
#   RESET_CMD="docker compose restart s1" bash perf/run.sh k6/transfer-check.js 3 -e NAME=baseline-600 -e RATE=600 ...
set -euo pipefail
export MSYS_NO_PATHCONV=1          # Git Bash on Windows: do not rewrite /api/... arguments

script=${1:?usage: bash perf/run.sh <script> [N] -e KEY=VALUE ...}
shift
runs=1
if [[ ${1:-} =~ ^[0-9]+$ ]]; then runs=$1; shift; fi

mkdir -p perf/results
lines=()
for ((i = 1; i <= runs; i++)); do
  echo "=== run $i of $runs: $script"
  if [[ -n ${RESET_CMD:-} ]]; then
    echo "--- reset: $RESET_CMD"
    bash -c "$RESET_CMD" > /dev/null 2>&1
    for _ in $(seq 1 60); do curl -sf -m 2 "http://localhost:${S1_PORT:-8081}/ready" > /dev/null && break; sleep 1; done
    curl -sf -m 2 "http://localhost:${S1_PORT:-8081}/ready" > /dev/null || { echo "s1 is not ready 60 seconds after the reset"; exit 1; }
    sleep 5
  fi
  out=$(docker compose run --rm k6 run --quiet "$@" "$script" 2>&1) || true
  echo "$out" | grep -v '^  RESULT' | grep -vE '^time=.*level=(info|warning)' || true
  line=$(echo "$out" | grep '^  RESULT' | sed 's/^  RESULT //') || true
  [[ -n $line ]] && lines+=("$line")
  if ((i < runs)); then sleep 10; fi
done

if ((${#lines[@]} > 1)); then
  echo "=== median of ${#lines[@]} runs"
  for key in p50_ms p95_ms p99_ms throughput_rps med_s; do
    vals=$(printf '%s\n' "${lines[@]}" | grep -o "\"$key\":[0-9.]*" | cut -d: -f2 | sort -n) || true
    [[ -z $vals ]] && continue
    n=$(echo "$vals" | wc -l)
    echo "  $key: $(echo "$vals" | sed -n "$(((n + 1) / 2))p")   (all: $(echo $vals))"
  done
fi
