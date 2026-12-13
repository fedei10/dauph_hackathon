#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

frontend() {
  (
    cd frontend
    export NEXT_TELEMETRY_DISABLED=1
    export NEXT_PUBLIC_API_URL=http://127.0.0.1:8310/api/v1
    export NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY="pk_test_$(printf 'fahm-qa.clerk.accounts.dev$' | base64)"
    export CLERK_SECRET_KEY=sk_test_synthetic
    npm run lint
    npm run typecheck
    npm run build
  )
}

# Never reuse a developer DB. The suite runs downgrade, upgrade and TRUNCATE.
database() {
  export TEST_POSTGRES_DB=fahm_quality_test TEST_POSTGRES_HOST=127.0.0.1
  export TEST_POSTGRES_USER=kelma TEST_POSTGRES_PASSWORD=kelma TEST_POSTGRES_SSLMODE=disable
  container=$(docker run -d --rm -p 127.0.0.1::5432 \
    -e POSTGRES_DB="$TEST_POSTGRES_DB" -e POSTGRES_USER="$TEST_POSTGRES_USER" \
    -e POSTGRES_PASSWORD="$TEST_POSTGRES_PASSWORD" postgres:17-alpine)
  trap 'docker stop "$container" >/dev/null' EXIT
  binding=$(docker port "$container" 5432/tcp)
  [[ "$binding" =~ ^127\.0\.0\.1:([0-9]+)$ ]]
  export TEST_POSTGRES_PORT="${BASH_REMATCH[1]}"
  for attempt in {1..30}; do
    if docker exec "$container" pg_isready -h 127.0.0.1 -U kelma -d "$TEST_POSTGRES_DB"; then
      return
    fi
    sleep 1
  done
  echo "Disposable PostgreSQL failed to become ready" >&2
  exit 1
}

case "${1:-all}" in
  all|backend|browser) (cd backend && uv sync --locked --inexact) ;;
  frontend) frontend; exit ;;
  *) echo "Usage: bash quality/check.sh [all|backend|frontend|browser]" >&2; exit 2 ;;
esac

database
if [[ ${1:-all} != browser ]]; then
  (cd backend && .venv/bin/python -m pytest -q)
  bash quality/types.sh --check
fi
if [[ ${1:-all} == all ]]; then frontend; fi
if [[ ${1:-all} != backend ]]; then
  (cd frontend && npm run e2e)
fi
