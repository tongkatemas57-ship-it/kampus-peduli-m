import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter } from 'k6/metrics';

const base = __ENV.BASE_URL || 'http://nginx';
const peak = Number(__ENV.PEAK_VUS || '50');
const warm = Math.min(20, peak);
const replicaHits = new Counter('replica_hits');

export const options = {
  scenarios: { portal_read: { executor: 'ramping-vus', startVUs: 0,
    stages: [
      { duration: '10s', target: warm },
      { duration: '20s', target: peak },
      { duration: '30s', target: peak },
      { duration: '10s', target: 0 },
    ],
    gracefulRampDown: '5s', gracefulStop: '5s',
  }},
  thresholds: {
    http_req_duration: ['p(95)<300'],
    http_req_failed: ['rate<0.01'],
    checks: ['rate==1'],
  },
};

export default function () {
  // Identical read-only traffic mix at every replica count.
  // Real dashboard summary + two transaction lists, no fabricated CPU delay.
  const endpoints = ['/summary', '/donations', '/expenses'];
  for (const path of endpoints) {
    const r = http.get(base + path, { tags: { endpoint: path }, timeout: '10s' });
    let body = {};
    try { body = r.json(); } catch (_) {}
    const id = r.headers['X-Handled-By'];
    if (id) replicaHits.add(1, { replica: id });
    check(r, {
      'HTTP status 200': resp => resp.status === 200,
      'replica ID matches response': () => !!id && body.served_by_container_id === id,
      'schema valid': () => path === '/summary'
        ? Number.isInteger(body.balance) && body.balance >= 0 && body.donated - body.spent === body.balance
        : Array.isArray(body.items),
    });
  }
  sleep(0.05);
}

function val(data, metric, key) {
  return data.metrics[metric]?.values?.[key] ?? null;
}

export function handleSummary(data) {
  const result = {
    replica_count: Number(__ENV.REPLICAS || 0),
    peak_vus: peak,
    timestamp: new Date().toISOString(),
    rps: val(data, 'http_reqs', 'rate'),
    requests: val(data, 'http_reqs', 'count'),
    p95_ms: val(data, 'http_req_duration', 'p(95)'),
    avg_ms: val(data, 'http_req_duration', 'avg'),
    error_rate: val(data, 'http_req_failed', 'rate'),
    check_rate: val(data, 'checks', 'rate'),
    duration_ms: data.state?.testRunDurationMs,
    raw: data,
  };
  const fmt = x => x === null ? 'n/a' : x.toFixed(2);
  const pass = result.p95_ms !== null && result.p95_ms < 300 && result.error_rate !== null &&
    result.error_rate < 0.01 && result.check_rate === 1;
  const output = '=== KAMPUS PEDULI | k6 summary ===\n' +
    'Replicas: '+result.replica_count+'; peak VUs: '+peak+'; requests: '+result.requests+'\n'+
    'Throughput: '+fmt(result.rps)+' RPS\n'+
    'p(95): '+fmt(result.p95_ms)+' ms\n'+
    'HTTP error: '+fmt(result.error_rate===null?null:100*result.error_rate)+'%\n'+
    'Checks: '+fmt(result.check_rate===null?null:100*result.check_rate)+'%\n'+
    'Thresholds: '+(pass?'PASS':'FAIL')+'\n';
  const files = { stdout: output };
  if (__ENV.REPORT_PATH) files[__ENV.REPORT_PATH] = JSON.stringify(result, null, 2);
  return files;
}
