# marketplace-backend

Backend for the Marketplace prototype (FastAPI, PostgreSQL, MinIO).

## Setup

Copy `.env.example` to `.env` and set variables (see plan for PostgreSQL and MinIO).

## Migrations

Apply migrations (requires configured `DATABASE__URL` and sync driver used automatically for migrations):

```bash
alembic upgrade head
```

Or via Python:

```bash
python -m alembic upgrade head
```

## Seed data

After migrations, run the seed script (requires MinIO/S3 configured; creates 100+ products, sellers, offers, placeholder images):

```bash
python -m scripts.seed
```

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
