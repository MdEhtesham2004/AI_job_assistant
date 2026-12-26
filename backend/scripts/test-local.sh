#!/usr/bin/env bash
# Run the same backend checks as GitHub CI, with a throwaway Postgres container.
#
#   cd backend && bash scripts/test-local.sh            # ruff, format, mypy, all tests
#   bash scripts/test-local.sh tests/test_outreach.py   # extra args go to pytest
#
# Needs Docker running. Only touches its own container (findmyjobs-pytest), which is
# removed at the end; the database lives in memory, so nothing is left behind.
set -euo pipefail
cd "$(dirname "$0")/.."

NAME=findmyjobs-pytest
export MSYS_NO_PATHCONV=1  # Git Bash on Windows: keep container paths like /var/lib/... as they are
PORT=55432  # not 5432 (local dev DB) or 5433 (compose DB)

docker info >/dev/null 2>&1 || { echo "Docker is not running: start Docker Desktop first."; exit 1; }
docker rm -f "$NAME" >/dev/null 2>&1 || true  # leftover from an interrupted run
trap 'docker rm -f "$NAME" >/dev/null 2>&1 || true' EXIT

docker run -d --name "$NAME" -p "127.0.0.1:$PORT:5432" --tmpfs /var/lib/postgresql/data \
  -e POSTGRES_USER=app -e POSTGRES_PASSWORD=test -e POSTGRES_DB=jobs_test \
  postgres:16-alpine >/dev/null
for _ in $(seq 30); do
  # -h: over TCP, so the temporary server Postgres runs during first-time setup doesn't count
  docker exec "$NAME" pg_isready -h 127.0.0.1 -U app -d jobs_test -q 2>/dev/null && break
  sleep 1
done

# Env vars win over backend/.env, so the suite can only reach the throwaway database.
export DATABASE_URL="postgresql+asyncpg://app:test@127.0.0.1:$PORT/jobs_test"
export TEST_DATABASE_URL="$DATABASE_URL"

uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run pytest -q "$@"
