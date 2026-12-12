#!/usr/bin/env sh
set -eu

echo "Applying Alembic database migrations..."
alembic upgrade head

echo "Seeding reference date dimension and default pipelines..."
python /app/database/seed.py

echo "Starting RetailFlow FastAPI server..."
exec uvicorn app.main:app --host "${API_HOST:-0.0.0.0}" --port "${API_PORT:-8000}"
