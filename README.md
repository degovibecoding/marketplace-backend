# marketplace-backend

Backend for the Marketplace prototype (FastAPI, PostgreSQL, MinIO).

## Docker Compose (рекомендуется)

Поднять всю инфраструктуру и backend одной командой:

```bash
docker compose up -d
```

Сервисы:
- **Backend API**: http://localhost:8000
- **OpenAPI (Swagger)**: http://localhost:8000/docs
- **PostgreSQL**: localhost:5432 (user `postgres`, password `postgres`, DB `marketplace`)
- **MinIO**: http://localhost:9000 (API), http://localhost:9001 (консоль), логин/пароль `minioadmin`

Админ в compose: логин `admin`, пароль `admin` (для тестов).

### Ручное тестирование API

1. **Проверка здоровья**  
   `GET http://localhost:8000/health` — ответ `{"status":"ok"}`.

2. **Документация**  
   Открыть в браузере: http://localhost:8000/docs — все эндпоинты и «Try it out».

3. **Публичный каталог (без авторизации)**  
   - Список товаров: `GET http://localhost:8000/v1/public/products?limit=10`  
   - Детали товара: `GET http://localhost:8000/v1/public/products/{product_id}` (id из списка).

4. **Логин админа**  
   - `POST http://localhost:8000/v1/admin/auth/login`  
   - Body (JSON): `{"username":"admin","password":"admin"}`  
   - В ответе — `access_token`. Использовать в заголовке: `Authorization: Bearer <token>`.

5. **Защищённые эндпоинты админа**  
   - Текущий админ: `GET http://localhost:8000/v1/admin/auth/me` с заголовком `Authorization: Bearer <token>`.  
   - Список товаров админа: `GET http://localhost:8000/v1/admin/products?limit=10` с тем же заголовком.  
   - Аналогично: продавцы, офферы — см. разделы в Swagger.

6. **Загрузка изображения к товару**  
   - Создайте товар: `POST /v1/admin/products` (JSON: name, price, stock, attributes).  
   - Загрузите картинку: `POST /v1/admin/products/{product_id}/image` — тело запроса: **multipart/form-data**, поле **`file`** (файл).  
   - Допустимые форматы: JPEG, PNG, WebP; макс. 5 MB.  
   - В Swagger: Authorize → в разделе AdminProducts выбрать `POST /v1/admin/products/{product_id}/image` → Try it out → указать `product_id` → в поле **file** нажать "Choose File" и выбрать изображение → Execute.  

Через Swagger (http://localhost:8000/docs): нажать «Authorize», ввести `Bearer <ваш_access_token>`, затем вызывать любые эндпоинты.

### Seed в Docker

Если нужны тестовые товары/офферы, запустить seed с переопределением entrypoint (в основном контейнере запускаются миграции и uvicorn):

```bash
docker compose run --rm --entrypoint python backend -m scripts.seed
```

При ошибке с timezone в seed — БД пустая, но API и логин работают; товары можно добавить через админ-API (Swagger).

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
