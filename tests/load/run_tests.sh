#!/bin/bash
# Tensor Portfolio - Load Test Runner
# Usage: ./run_tests.sh [scenario] [environment]
# Examples:
#   ./run_tests.sh                    # Run default (quick, local)
#   ./run_tests.sh normal staging     # Run normal test on staging
#   ./run_tests.sh stress production  # Run stress test on production

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESULTS_DIR="${SCRIPT_DIR}/results"

# Default values
SCENARIO="${1:-quick}"
ENVIRONMENT="${2:-local}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# Environment URLs
case "$ENVIRONMENT" in
  local)
    BASE_URL="http://localhost:8000"
    ;;
  staging)
    BASE_URL="${STAGING_API_URL:-https://staging-api.tensor-portfolio.com}"
    ;;
  production)
    BASE_URL="${PROD_API_URL:-https://api.tensor-portfolio.com}"
    ;;
  *)
    echo "Unknown environment: $ENVIRONMENT"
    echo "Valid options: local, staging, production"
    exit 1
    ;;
esac

# Scenario configuration
case "$SCENARIO" in
  quick)
    VUS=5
    DURATION="1m"
    ;;
  normal)
    VUS=50
    DURATION="10m"
    ;;
  stress)
    VUS=200
    DURATION="15m"
    ;;
  soak)
    VUS=30
    DURATION="2h"
    ;;
  full)
    # Run the full scenario-based test
    echo "Running full test suite against $ENVIRONMENT..."
    k6 run \
      -e BASE_URL="$BASE_URL" \
      -e TEST_USER_EMAIL="${TEST_USER_EMAIL:-loadtest@example.com}" \
      -e TEST_USER_PASSWORD="${TEST_USER_PASSWORD:-LoadTest123!}" \
      --out json="${RESULTS_DIR}/${SCENARIO}_${ENVIRONMENT}_${TIMESTAMP}.json" \
      "${SCRIPT_DIR}/load_test.js"
    exit 0
    ;;
  *)
    echo "Unknown scenario: $SCENARIO"
    echo "Valid options: quick, normal, stress, soak, full"
    exit 1
    ;;
esac

echo "========================================"
echo "Tensor Portfolio Load Test"
echo "========================================"
echo "Scenario:    $SCENARIO"
echo "Environment: $ENVIRONMENT"
echo "Base URL:    $BASE_URL"
echo "VUs:         $VUS"
echo "Duration:    $DURATION"
echo "========================================"
echo ""

# Create results directory if it doesn't exist
mkdir -p "$RESULTS_DIR"

# Check if k6 is installed
if ! command -v k6 &> /dev/null; then
    echo "Error: k6 is not installed."
    echo "Install with: brew install k6 (macOS) or see https://k6.io/docs/getting-started/installation/"
    exit 1
fi

# Check if API is accessible
echo "Checking API availability..."
if ! curl -s -o /dev/null -w "%{http_code}" "${BASE_URL}/health" | grep -q "200"; then
    echo "Warning: API health check failed at ${BASE_URL}/health"
    echo "Make sure the API is running before continuing."
    read -p "Continue anyway? (y/N) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
fi

# Run k6 test
echo "Starting load test..."
k6 run \
  --vus "$VUS" \
  --duration "$DURATION" \
  -e BASE_URL="$BASE_URL" \
  -e TEST_USER_EMAIL="${TEST_USER_EMAIL:-loadtest@example.com}" \
  -e TEST_USER_PASSWORD="${TEST_USER_PASSWORD:-LoadTest123!}" \
  --out json="${RESULTS_DIR}/${SCENARIO}_${ENVIRONMENT}_${TIMESTAMP}.json" \
  --summary-export="${RESULTS_DIR}/${SCENARIO}_${ENVIRONMENT}_${TIMESTAMP}_summary.json" \
  "${SCRIPT_DIR}/load_test.js"

echo ""
echo "========================================"
echo "Test Complete!"
echo "========================================"
echo "Results saved to: ${RESULTS_DIR}/${SCENARIO}_${ENVIRONMENT}_${TIMESTAMP}.json"
echo ""
