# marketplace-backend: FastAPI + PostgreSQL (async) + MinIO
FROM python:3.12-slim

WORKDIR /app

# Install dependencies (psycopg2 for Alembic migrations; runtime uses asyncpg)
COPY pyproject.toml README.md ./
COPY app ./app
COPY scripts ./scripts
COPY alembic ./alembic
COPY alembic.ini ./

RUN pip install --no-cache-dir . "psycopg2-binary" "pwdlib[bcrypt]" "python-multipart"

EXPOSE 8000

# Run migrations then start uvicorn (override with docker run ... uvicorn ... to skip migrations)
ENTRYPOINT ["sh", "-c", "python -m alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
