// Load test for POST /api/v1/accounts/transfer-check (S1, requirement ACC-NFR-01).
//
//   bash perf/run.sh k6/transfer-check.js 3 -e NAME=baseline -e BASE_URL=http://s1:8081/api/v1 -e RATE=50 -e P95_MS=100
//
// Every request takes a random line of perf/data/pairs.tsv (made by perf/make_pairs.py): the token of the owner of
// the source account, the source Sheba and the destination Sheba. So the test does not hit one hot row, and every
// request is authorised the way S3 does it.
import http from 'k6/http';
import { check } from 'k6';
import { SharedArray } from 'k6/data';
import { loadOptions, loadSummary } from './lib/common.js';

const BASE_URL = __ENV.BASE_URL || 'http://s1:8081/api/v1';
const pairs = new SharedArray('pairs', () =>
  open(`../${__ENV.PAIRS || 'data/pairs.tsv'}`)
    .split(/\r?\n/)
    .filter(Boolean)
    .map((line) => {
      const [token, source, destination] = line.split('\t');
      return { token, source, destination };
    }));

export const options = loadOptions();

export default function () {
  const pair = pairs[Math.floor(Math.random() * pairs.length)];
  const res = http.post(
    `${BASE_URL}/accounts/transfer-check`,
    JSON.stringify({ source_sheba: pair.source, destination_sheba: pair.destination }),
    {
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${pair.token}`,
        'X-Correlation-ID': `k6-${__VU}-${__ITER}`,
      },
      tags: { name: 'POST /accounts/transfer-check' },   // one name for all Sheba numbers
    });
  check(res, {
    'status is 200': (r) => r.status === 200,
    'source is active': (r) => r.status === 200 && r.json('source.active') === true,
    'destination is found': (r) => r.status === 200 && r.json('destination.found') === true,
  });
}

export function handleSummary(data) {
  return loadSummary(data);
}
