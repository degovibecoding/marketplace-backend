#!/bin/sh
set -e
# Migrations: require DATABASE__URL (async URL ok; alembic uses sync driver internally)
python -m alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
