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
