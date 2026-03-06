# marketplace-backend

Backend for the Marketplace prototype (FastAPI, PostgreSQL, MinIO).

## Setup

1. Copy `.env.example` to `.env` and set variables (see [Environment](#environment)).
2. Start PostgreSQL and MinIO (e.g. locally or via Docker).

### Environment

All configuration is via environment variables. See `.env.example` for the full list:

| Group | Variables |
|-------|-----------|
| App | `APP__ENV`, `APP__CORS_ORIGINS` |
| Database | `DATABASE__URL` (e.g. `postgresql+asyncpg://user:pass@host:5432/dbname`) |
| Auth | `AUTH__JWT_SECRET`, `AUTH__JWT_TTL_MINUTES` |
| Admin | `ADMIN__USERNAME`, `ADMIN__PASSWORD_HASH` (bcrypt/argon2) |
| S3/MinIO | `S3__ENDPOINT_URL`, `S3__REGION`, `S3__ACCESS_KEY`, `S3__SECRET_KEY`, `S3__BUCKET`, `S3__PUBLIC_BASE_URL`, `S3__URL_MODE` |

### Running PostgreSQL and MinIO (Docker)

Example for local development:

```bash
# PostgreSQL (data in ./pgdata)
docker run -d --name postgres -e POSTGRES_USER=postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=marketplace -p 5432:5432 -v "%cd%\\pgdata:/var/lib/postgresql/data" postgres:16-alpine

# MinIO (data in ./minio-data)
docker run -d --name minio -p 9000:9000 -p 9001:9001 -v "%cd%\\minio-data:/data" minio/minio server /data --console-address ":9001"
```

Create the bucket `marketplace` (e.g. via MinIO console http://localhost:9001) or let the app ensure it on first run.

## Migrations

Apply migrations (uses sync driver from `DATABASE__URL` automatically):

```bash
python -m alembic upgrade head
```

## Seed data

After migrations, run the seed script (requires MinIO configured; creates 100+ products, sellers, offers, placeholder images):

```bash
python -m scripts.seed
```

## Run backend

**Local:**

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API: http://localhost:8000. OpenAPI: http://localhost:8000/docs.

**Docker:**

Build and run (entrypoint runs `alembic upgrade head` then uvicorn):

```bash
docker build -t marketplace-backend .
docker run -p 8000:8000 --env-file .env marketplace-backend
```

Or override entrypoint to only start the server (migrations already applied):

```bash
docker run -p 8000:8000 --env-file .env --entrypoint uvicorn marketplace-backend app.main:app --host 0.0.0.0 --port 8000
```

Ensure `DATABASE__URL` points to the database reachable from the container (e.g. `host.docker.internal` or service name in compose).

To smoke-check the container: after `docker run`, open http://localhost:8000/health and http://localhost:8000/docs.

## Tests

Test pyramid: **unit** (logic, services, schemas), **integration** (API + DB, repositories), **smoke** (key HTTP scenarios).

Run all tests:

```bash
pytest
```

Run by layer:

```bash
pytest tests/unit
pytest tests/integration
pytest tests/smoke
```

Smoke suite covers: health check, public list products, product details, admin login.
