#!/bin/sh
set -e

# Run Alembic migrations unless explicitly skipped.
if [ "$SKIP_ALEMBIC" != "1" ]; then
    echo "Running database migrations..."
    uv run alembic upgrade head
fi

# Start the application server.
exec uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
