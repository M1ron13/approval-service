#!/bin/sh
set -e

# Auto-migrate on start (idempotent: alembic no-ops if already at head).
echo "Running database migrations..."
alembic upgrade head

echo "Starting: $*"
exec "$@"
