/**
 * Tensor Portfolio - K6 Load Testing Script
 *
 * Run with: k6 run tests/load/load_test.js
 * Run with options: k6 run --vus 50 --duration 5m tests/load/load_test.js
 * Run with environment: k6 run -e BASE_URL=https://api.tensor-portfolio.com tests/load/load_test.js
 */

import http from 'k6/http';
import { check, group, sleep, fail } from 'k6';
import { Rate, Trend, Counter } from 'k6/metrics';
import { randomString, randomIntBetween } from 'https://jslib.k6.io/k6-utils/1.2.0/index.js';

// Custom metrics
const errorRate = new Rate('errors');
const authSuccessRate = new Rate('auth_success');
const portfolioLoadTime = new Trend('portfolio_load_time');
const optimizationTime = new Trend('optimization_time');
const apiRequestsCounter = new Counter('api_requests');

// Configuration
const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const TEST_USER_EMAIL = __ENV.TEST_USER_EMAIL || 'loadtest@example.com';
const TEST_USER_PASSWORD = __ENV.TEST_USER_PASSWORD || 'LoadTest123!';

// Test scenarios
export const options = {
  scenarios: {
    // Smoke test - basic functionality check
    smoke: {
      executor: 'constant-vus',
      vus: 1,
      duration: '30s',
      tags: { scenario: 'smoke' },
      exec: 'smokeTest',
      startTime: '0s',
    },

    // Load test - normal expected load
    load: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '2m', target: 20 },   // Ramp up to 20 users
        { duration: '5m', target: 20 },   // Stay at 20 users
        { duration: '2m', target: 50 },   // Ramp up to 50 users
        { duration: '5m', target: 50 },   // Stay at 50 users
        { duration: '2m', target: 0 },    // Ramp down
      ],
      tags: { scenario: 'load' },
      exec: 'loadTest',
      startTime: '30s',
    },

    // Stress test - beyond normal load
    stress: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '2m', target: 50 },   // Ramp up
        { duration: '5m', target: 50 },   // Hold
        { duration: '2m', target: 100 },  // Push higher
        { duration: '5m', target: 100 },  // Hold
        { duration: '2m', target: 150 },  // Push to stress
        { duration: '5m', target: 150 },  // Hold at stress
        { duration: '5m', target: 0 },    // Ramp down
      ],
      tags: { scenario: 'stress' },
      exec: 'stressTest',
      startTime: '17m',
    },

    // Spike test - sudden traffic burst
    spike: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '30s', target: 10 },   // Warm up
        { duration: '30s', target: 200 },  // Spike!
        { duration: '1m', target: 200 },   // Hold spike
        { duration: '30s', target: 10 },   // Scale down
        { duration: '1m', target: 10 },    // Recovery
        { duration: '30s', target: 0 },    // Ramp down
      ],
      tags: { scenario: 'spike' },
      exec: 'spikeTest',
      startTime: '43m',
    },
  },

  thresholds: {
    // Overall thresholds
    http_req_duration: ['p(95)<500', 'p(99)<1000'],  // 95% < 500ms, 99% < 1s
    http_req_failed: ['rate<0.01'],                   // Less than 1% failed requests
    errors: ['rate<0.05'],                            // Error rate under 5%

    // Scenario-specific thresholds
    'http_req_duration{scenario:smoke}': ['p(95)<200'],
    'http_req_duration{scenario:load}': ['p(95)<500'],
    'http_req_duration{scenario:stress}': ['p(95)<1000'],

    // Custom metric thresholds
    auth_success: ['rate>0.95'],                      // Auth should succeed 95%+
    portfolio_load_time: ['p(95)<800'],               // Portfolio load under 800ms
    optimization_time: ['p(95)<5000'],                // Optimization under 5s
  },
};

// Helper: Get auth token
function getAuthToken() {
  const loginRes = http.post(`${BASE_URL}/api/v1/auth/login`, JSON.stringify({
    email: TEST_USER_EMAIL,
    password: TEST_USER_PASSWORD,
  }), {
    headers: { 'Content-Type': 'application/json' },
    tags: { name: 'login' },
  });

  const success = check(loginRes, {
    'login successful': (r) => r.status === 200,
    'has access token': (r) => r.json('access_token') !== undefined,
  });

  authSuccessRate.add(success);

  if (!success) {
    console.error(`Login failed: ${loginRes.status} - ${loginRes.body}`);
    return null;
  }

  return loginRes.json('access_token');
}

// Helper: Create authenticated headers
function authHeaders(token) {
  return {
    'Content-Type': 'application/json',
    'Authorization': `Bearer ${token}`,
  };
}

// Smoke Test - Basic functionality
export function smokeTest() {
  group('Health Checks', () => {
    // Health endpoint
    const healthRes = http.get(`${BASE_URL}/health`, {
      tags: { name: 'health' },
    });

    check(healthRes, {
      'health check returns 200': (r) => r.status === 200,
      'health check is healthy': (r) => r.json('status') === 'healthy',
    });

    // Ready endpoint
    const readyRes = http.get(`${BASE_URL}/health/ready`, {
      tags: { name: 'ready' },
    });

    check(readyRes, {
      'ready check returns 200': (r) => r.status === 200,
    });

    apiRequestsCounter.add(2);
  });

  sleep(1);
}

// Load Test - Normal traffic patterns
export function loadTest() {
  const token = getAuthToken();
  if (!token) {
    errorRate.add(1);
    sleep(5);
    return;
  }

  const headers = authHeaders(token);

  group('Portfolio Operations', () => {
    // Get portfolio summary
    const startTime = Date.now();
    const portfolioRes = http.get(`${BASE_URL}/api/v1/portfolio/summary`, {
      headers,
      tags: { name: 'portfolio_summary' },
    });
    portfolioLoadTime.add(Date.now() - startTime);

    const portfolioSuccess = check(portfolioRes, {
      'portfolio summary returns 200': (r) => r.status === 200,
      'portfolio has holdings': (r) => r.json('holdings') !== undefined,
    });

    if (!portfolioSuccess) {
      errorRate.add(1);
    }

    apiRequestsCounter.add(1);
    sleep(randomIntBetween(1, 3));

    // Get holdings list
    const holdingsRes = http.get(`${BASE_URL}/api/v1/portfolio/holdings`, {
      headers,
      tags: { name: 'holdings_list' },
    });

    check(holdingsRes, {
      'holdings returns 200': (r) => r.status === 200,
    });

    apiRequestsCounter.add(1);
    sleep(randomIntBetween(1, 2));
  });

  group('Market Data', () => {
    // Get market overview
    const marketRes = http.get(`${BASE_URL}/api/v1/market/overview`, {
      headers,
      tags: { name: 'market_overview' },
    });

    check(marketRes, {
      'market overview returns 200': (r) => r.status === 200,
    });

    apiRequestsCounter.add(1);
    sleep(randomIntBetween(1, 2));

    // Get price for a symbol
    const symbols = ['RELIANCE.NS', 'TCS.NS', 'INFY.NS', 'HDFCBANK.NS', 'ICICIBANK.NS'];
    const symbol = symbols[randomIntBetween(0, symbols.length - 1)];

    const priceRes = http.get(`${BASE_URL}/api/v1/market/price/${symbol}`, {
      headers,
      tags: { name: 'price_quote' },
    });

    check(priceRes, {
      'price quote returns 200 or 404': (r) => r.status === 200 || r.status === 404,
    });

    apiRequestsCounter.add(1);
  });

  sleep(randomIntBetween(2, 5));
}

// Stress Test - Heavy load with optimizations
export function stressTest() {
  const token = getAuthToken();
  if (!token) {
    errorRate.add(1);
    sleep(5);
    return;
  }

  const headers = authHeaders(token);

  group('Heavy Operations', () => {
    // Portfolio summary
    const portfolioRes = http.get(`${BASE_URL}/api/v1/portfolio/summary`, {
      headers,
      tags: { name: 'portfolio_summary' },
    });

    check(portfolioRes, {
      'portfolio summary returns 200': (r) => r.status === 200,
    });

    apiRequestsCounter.add(1);
    sleep(1);

    // Analytics - heavier computation
    const analyticsRes = http.get(`${BASE_URL}/api/v1/analytics/performance?period=1y`, {
      headers,
      tags: { name: 'analytics' },
    });

    check(analyticsRes, {
      'analytics returns 200': (r) => r.status === 200 || r.status === 404,
    });

    apiRequestsCounter.add(1);
    sleep(1);

    // Risk metrics
    const riskRes = http.get(`${BASE_URL}/api/v1/analytics/risk`, {
      headers,
      tags: { name: 'risk_metrics' },
    });

    check(riskRes, {
      'risk metrics returns 200': (r) => r.status === 200 || r.status === 404,
    });

    apiRequestsCounter.add(1);
  });

  // Occasionally trigger optimization (10% of requests)
  if (Math.random() < 0.1) {
    group('Optimization', () => {
      const startTime = Date.now();
      const optimizeRes = http.post(`${BASE_URL}/api/v1/optimization/run`, JSON.stringify({
        risk_tolerance: 0.5,
        investment_horizon: 365,
        rebalance_threshold: 0.05,
      }), {
        headers,
        tags: { name: 'optimization' },
        timeout: '30s',
      });
      optimizationTime.add(Date.now() - startTime);

      check(optimizeRes, {
        'optimization accepted': (r) => r.status === 200 || r.status === 202 || r.status === 404,
      });

      apiRequestsCounter.add(1);
    });
  }

  sleep(randomIntBetween(1, 3));
}

// Spike Test - Burst traffic
export function spikeTest() {
  // Quick health check
  const healthRes = http.get(`${BASE_URL}/health`, {
    tags: { name: 'health' },
  });

  check(healthRes, {
    'health check under spike': (r) => r.status === 200,
  });

  apiRequestsCounter.add(1);

  // Try to authenticate
  const token = getAuthToken();
  if (token) {
    const headers = authHeaders(token);

    // Quick portfolio check
    const portfolioRes = http.get(`${BASE_URL}/api/v1/portfolio/summary`, {
      headers,
      tags: { name: 'portfolio_summary' },
    });

    const success = check(portfolioRes, {
      'portfolio under spike': (r) => r.status === 200 || r.status === 429,
    });

    if (!success) {
      errorRate.add(1);
    }

    apiRequestsCounter.add(1);
  }

  sleep(randomIntBetween(0, 1));
}

// Default function for quick manual runs
export default function() {
  loadTest();
}

// Setup function - runs once before the test
export function setup() {
  console.log(`Testing against: ${BASE_URL}`);

  // Verify API is accessible
  const healthRes = http.get(`${BASE_URL}/health`);
  if (healthRes.status !== 200) {
    fail(`API is not accessible: ${healthRes.status}`);
  }

  console.log('API is accessible, starting load test...');

  return {
    startTime: Date.now(),
  };
}

// Teardown function - runs once after the test
export function teardown(data) {
  const duration = (Date.now() - data.startTime) / 1000;
  console.log(`Test completed in ${duration.toFixed(2)} seconds`);
}

// Handle summary for custom reporting
export function handleSummary(data) {
  return {
    'stdout': textSummary(data, { indent: ' ', enableColors: true }),
    'tests/load/results/summary.json': JSON.stringify(data, null, 2),
    'tests/load/results/summary.html': htmlReport(data),
  };
}

// Text summary helper
function textSummary(data, options) {
  const indent = options.indent || '';
  let summary = '\n' + indent + '=== LOAD TEST SUMMARY ===\n\n';

  // Key metrics
  const metrics = data.metrics;

  summary += indent + 'Request Metrics:\n';
  summary += indent + `  Total Requests: ${metrics.http_reqs?.values?.count || 0}\n`;
  summary += indent + `  Request Rate: ${(metrics.http_reqs?.values?.rate || 0).toFixed(2)}/s\n`;
  summary += indent + `  Avg Duration: ${(metrics.http_req_duration?.values?.avg || 0).toFixed(2)}ms\n`;
  summary += indent + `  P95 Duration: ${(metrics.http_req_duration?.values['p(95)'] || 0).toFixed(2)}ms\n`;
  summary += indent + `  P99 Duration: ${(metrics.http_req_duration?.values['p(99)'] || 0).toFixed(2)}ms\n`;
  summary += indent + `  Failed: ${(metrics.http_req_failed?.values?.rate || 0) * 100}%\n\n`;

  // Custom metrics
  summary += indent + 'Custom Metrics:\n';
  summary += indent + `  Auth Success Rate: ${((metrics.auth_success?.values?.rate || 0) * 100).toFixed(2)}%\n`;
  summary += indent + `  Error Rate: ${((metrics.errors?.values?.rate || 0) * 100).toFixed(2)}%\n`;
  summary += indent + `  Portfolio P95: ${(metrics.portfolio_load_time?.values['p(95)'] || 0).toFixed(2)}ms\n`;
  summary += indent + `  Optimization P95: ${(metrics.optimization_time?.values['p(95)'] || 0).toFixed(2)}ms\n`;

  // Threshold results
  summary += '\n' + indent + 'Threshold Results:\n';
  for (const [name, threshold] of Object.entries(data.thresholds || {})) {
    const status = threshold.ok ? 'PASS' : 'FAIL';
    summary += indent + `  ${name}: ${status}\n`;
  }

  return summary;
}

// HTML report helper
function htmlReport(data) {
  const metrics = data.metrics;

  return `<!DOCTYPE html>
<html>
<head>
  <title>Tensor Portfolio Load Test Results</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; margin: 40px; background: #f5f5f5; }
    .container { max-width: 1200px; margin: 0 auto; }
    h1 { color: #333; }
    .card { background: white; border-radius: 8px; padding: 20px; margin: 20px 0; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
    .metric { display: flex; justify-content: space-between; padding: 10px 0; border-bottom: 1px solid #eee; }
    .metric:last-child { border-bottom: none; }
    .metric-name { font-weight: 500; }
    .metric-value { color: #666; }
    .pass { color: #22c55e; }
    .fail { color: #ef4444; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; }
    table { width: 100%; border-collapse: collapse; }
    th, td { text-align: left; padding: 12px; border-bottom: 1px solid #eee; }
    th { background: #f9f9f9; font-weight: 600; }
  </style>
</head>
<body>
  <div class="container">
    <h1>Tensor Portfolio Load Test Results</h1>
    <p>Generated: ${new Date().toISOString()}</p>

    <div class="grid">
      <div class="card">
        <h2>Request Metrics</h2>
        <div class="metric">
          <span class="metric-name">Total Requests</span>
          <span class="metric-value">${metrics.http_reqs?.values?.count || 0}</span>
        </div>
        <div class="metric">
          <span class="metric-name">Request Rate</span>
          <span class="metric-value">${(metrics.http_reqs?.values?.rate || 0).toFixed(2)}/s</span>
        </div>
        <div class="metric">
          <span class="metric-name">Average Duration</span>
          <span class="metric-value">${(metrics.http_req_duration?.values?.avg || 0).toFixed(2)}ms</span>
        </div>
        <div class="metric">
          <span class="metric-name">P95 Duration</span>
          <span class="metric-value">${(metrics.http_req_duration?.values['p(95)'] || 0).toFixed(2)}ms</span>
        </div>
        <div class="metric">
          <span class="metric-name">P99 Duration</span>
          <span class="metric-value">${(metrics.http_req_duration?.values['p(99)'] || 0).toFixed(2)}ms</span>
        </div>
        <div class="metric">
          <span class="metric-name">Failed Requests</span>
          <span class="metric-value">${((metrics.http_req_failed?.values?.rate || 0) * 100).toFixed(2)}%</span>
        </div>
      </div>

      <div class="card">
        <h2>Custom Metrics</h2>
        <div class="metric">
          <span class="metric-name">Auth Success Rate</span>
          <span class="metric-value">${((metrics.auth_success?.values?.rate || 0) * 100).toFixed(2)}%</span>
        </div>
        <div class="metric">
          <span class="metric-name">Error Rate</span>
          <span class="metric-value">${((metrics.errors?.values?.rate || 0) * 100).toFixed(2)}%</span>
        </div>
        <div class="metric">
          <span class="metric-name">Portfolio Load P95</span>
          <span class="metric-value">${(metrics.portfolio_load_time?.values['p(95)'] || 0).toFixed(2)}ms</span>
        </div>
        <div class="metric">
          <span class="metric-name">Optimization P95</span>
          <span class="metric-value">${(metrics.optimization_time?.values['p(95)'] || 0).toFixed(2)}ms</span>
        </div>
      </div>
    </div>

    <div class="card">
      <h2>Threshold Results</h2>
      <table>
        <thead>
          <tr>
            <th>Metric</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          ${Object.entries(data.thresholds || {}).map(([name, threshold]) => `
          <tr>
            <td>${name}</td>
            <td class="${threshold.ok ? 'pass' : 'fail'}">${threshold.ok ? 'PASS' : 'FAIL'}</td>
          </tr>
          `).join('')}
        </tbody>
      </table>
    </div>
  </div>
</body>
</html>`;
}
