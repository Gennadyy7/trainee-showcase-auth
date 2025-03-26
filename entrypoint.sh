#!/bin/sh

echo "Applying database migrations..."
alembic upgrade head || {
  echo "Migrations failed. Exiting..."
  exit 1
}

echo "Starting FastAPI application..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload