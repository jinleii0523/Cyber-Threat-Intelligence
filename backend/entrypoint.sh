#!/bin/sh
set -e

# Wait for Postgres / Redis / OpenSearch (best-effort; does not block forever).
python -m scripts.wait_for_it || true

# Only the api container migrates, to avoid concurrent Alembic runs.
if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
  echo "[entrypoint] running alembic upgrade head"
  alembic upgrade head
fi

exec "$@"
