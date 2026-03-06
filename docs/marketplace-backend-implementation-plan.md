# План реализации marketplace-backend

Документ описывает детальный план реализации только части **marketplace-backend** в рамках тестового задания «Marketplace Prototype (Fullstack)». Основа плана: требования из `20260302_080853_Тестовое_задание_midde_fullstack.pdf`, включая Приложение A (OpenAPI) и Приложение B (минимальная модель данных). Там, где задание не задает точную техреализацию, ниже зафиксированы конкретные инженерные решения, чтобы план был пригоден как рабочий blueprint для разработки.

---

## 1. Резюме scope

### 1.1 Что входит в marketplace-backend

- HTTP API для публичной витрины и админки по контракту из Приложения A.
- Асинхронная работа с PostgreSQL через FastAPI + SQLAlchemy 2.x async + asyncpg.
- Миграции Alembic и seed тестовыми данными.
- Интеграция с S3-совместимым хранилищем MinIO для изображений товаров.
- Аутентификация админа через login/password с выдачей Bearer JWT.
- Базовая production-ориентированная инфраструктура backend: конфигурация через env, логирование, обработка ошибок, CORS, smoke/integration тесты.

### 1.2 Что не входит в scope этого плана

- Реализация frontend и FSD-структуры фронтенда.
- Полный docker-compose всего стека, если он будет жить в другом репозитории.
- Нефункциональные enterprise-задачи вроде refresh-token flow, RBAC с ролями, background workers, аудит-логов, CI/CD beyond minimal.

### 1.3 Зависимости от других частей системы

| Зависимость | Что требуется от нее | Что backend ожидает |
|-------------|----------------------|---------------------|
| `PostgreSQL` | Сервис в compose, volume вне контейнера | `DATABASE_URL`, доступность БД до старта приложения или при первом запросе |
| `MinIO` | Сервис в compose, volume вне контейнера | `S3_ENDPOINT_URL`, credentials, bucket, сетевой доступ |
| `Frontend` | Вызывает контрактные endpoint'ы | стабильные JSON-ответы, CORS, image URL |
| `Docker Compose` | Поднимает минимум `postgres`, `minio`, `backend`, `frontend` | env-конфиг без секретов в репозитории |

### 1.4 Обязательный стек из задания

- `Python`
- `FastAPI`
- все endpoint'ы только `async def`
- `PostgreSQL`
- `asyncpg`
- `SQLAlchemy 2.x` async (`sqlalchemy.ext.asyncio`)
- `Alembic`
- `MinIO`

---

## 2. Требования и критерии приемки для backend

### 2.1 Обязательные функции

1. Публичный список товаров для главной страницы с постраничной подгрузкой.
2. Детализация товара с атрибутами и offers, сортируемыми по `price` или `delivery_date`.
3. Админский логин и выдача bearer-токена.
4. CRUD товаров.
5. Управление атрибутами товара.
6. Операции с sellers в объеме контракта: список и создание.
7. CRUD offers в объеме контракта.
8. Загрузка изображения товара через `multipart/form-data` в S3/MinIO.

### 2.2 Ограничения из задания

- Нельзя использовать sync PostgreSQL driver в runtime.
- Нельзя делать sync-доступ к БД в request handler'ах.
- Данные PostgreSQL и MinIO должны жить вне контейнеров.
- Конфигурация только через env; секреты не коммитятся.

### 2.3 Критерии приемки, которые должен закрыть backend

- Есть схема БД, миграции, seed.
- Seed создает минимум 100 товаров, 2-6 атрибутов на товар, 2-10 offers на товар.
- Даты доставки в seed попадают на текущую неделю.
- Изображения доступны по URL.
- Публичный API поддерживает пагинацию для infinite scroll.
- Детализация возвращает offers и attributes.
- Админские endpoint'ы дают CRUD и upload изображения.
- Есть минимум smoke-тесты ключевых endpoint'ов.
- Есть базовая валидация и корректные HTTP-статусы.
- Есть CORS для локального запуска.

---

## 3. Анализ контрактов

### 3.1 Схемы из OpenAPI, которые backend обязан реализовать

- `ErrorResponse`: `error`, `message`, `details?`
- `Money`: `amount`, `currency`
- `ProductAttribute`: `key`, `value`
- `Seller`: `id`, `name`, `rating`
- `Offer`: `id`, `seller`, `price`, `delivery_date`
- `ProductListItem`: `id`, `name`, `thumbnail_url`, `price`, `stock`, `nearest_delivery_date`
- `ProductDetails`: `id`, `name`, `image_url`, `attributes`, `offers`
- `AdminLoginRequest`, `AdminLoginResponse`
- `AdminProductCreate`, `AdminProductUpdate`, `AdminProductResponse`
- `AdminSellerCreate`, `AdminSellerResponse`
- `AdminOfferCreate`, `AdminOfferUpdate`, `AdminOfferResponse`

### 3.2 Контрактные endpoint'ы и ответы

| Метод | Путь | Назначение | Ответы по контракту |
|-------|------|------------|---------------------|
| `GET` | `/v1/public/products` | список товаров | `200`, `400` |
| `GET` | `/v1/public/products/{product_id}` | детализация товара | `200`, `404` |
| `POST` | `/v1/admin/auth/login` | логин админа | `200`, `401` |
| `GET` | `/v1/admin/products` | список товаров для админки | `200`, `401` |
| `POST` | `/v1/admin/products` | создание товара | `201`, `401` |
| `GET` | `/v1/admin/products/{product_id}` | получение товара | `200`, `404`, `401` |
| `PUT` | `/v1/admin/products/{product_id}` | обновление товара | `200`, `404`, `401` |
| `DELETE` | `/v1/admin/products/{product_id}` | удаление товара | `204`, `401` |
| `POST` | `/v1/admin/products/{product_id}/image` | загрузка изображения | `200`, `401` |
| `GET` | `/v1/admin/sellers` | список sellers | `200`, `401` |
| `POST` | `/v1/admin/sellers` | создание seller | `201`, `401` |
| `GET` | `/v1/admin/products/{product_id}/offers` | список offers товара | `200`, `401` |
| `POST` | `/v1/admin/products/{product_id}/offers` | создание offer | `201`, `401` |
| `PUT` | `/v1/admin/offers/{offer_id}` | обновление offer | `200`, `401` |
| `DELETE` | `/v1/admin/offers/{offer_id}` | удаление offer | `204`, `401` |

### 3.3 Важные параметры контрактов

- Публичный список: `limit` 1..100, `cursor?`, `offset?`
- Админский список товаров: `limit` 1..100, `cursor?`
- Детализация товара: `offers_sort=price|delivery_date`, по умолчанию `price`
- Ответы списков: всегда `{ items, next_cursor }`

### 3.4 Модель данных из Приложения B

Базовые таблицы:

- `products`
- `product_attributes`
- `sellers`
- `offers`

Обязательные поля:

- `products.price_amount`, `products.price_currency`
- `products.image_object_key`, `products.thumbnail_object_key`
- `offers.price_amount`, `offers.price_currency`, `offers.delivery_date`

Примечание из задания: `nearest_delivery_date` допустимо считать на лету как `MIN(offers.delivery_date)`. Для этого проекта это оптимальный вариант: меньше риска рассинхронизации, чем при денормализации.

---

## 4. Зафиксированные технические решения

Ниже решения, которых нет напрямую в задании, но которые стоит принять сразу, чтобы реализация была последовательной.

### 4.1 Архитектурный стиль

Использовать слоистую структуру:

- `api` отвечает только за HTTP: роуты, dependencies, статус-коды, маппинг schema <-> service.
- `services` содержит бизнес-операции и транзакционные сценарии.
- `repositories` инкапсулируют SQLAlchemy-запросы.
- `models` описывают ORM-модели.
- `schemas` описывают Pydantic DTO для API.
- `core` хранит config, security, db, exceptions, logging.

### 4.2 Рекомендуемая структура каталогов

```text
app/
  main.py
  api/
    deps.py
    error_handlers.py
    v1/
      router.py
      public_products.py
      admin_auth.py
      admin_products.py
      admin_sellers.py
      admin_offers.py
  core/
    config.py
    db.py
    logging.py
    security.py
    exceptions.py
    pagination.py
  models/
    base.py
    product.py
    seller.py
    offer.py
  repositories/
    product_repository.py
    seller_repository.py
    offer_repository.py
  schemas/
    common.py
    public_products.py
    admin_auth.py
    admin_products.py
    admin_sellers.py
    admin_offers.py
    errors.py
  services/
    public_catalog_service.py
    admin_product_service.py
    admin_seller_service.py
    admin_offer_service.py
    image_service.py
    auth_service.py
  integrations/
    s3_client.py
  scripts/
    seed.py
tests/
  conftest.py
  factories/
  integration/
  unit/
  smoke/
```

### 4.3 Выбор пагинации

Оптимальное решение: **cursor-based pagination** как основная стратегия для `public` и `admin products`.

Почему:

- better fit для infinite scroll, чем offset
- стабильнее при изменении данных
- соответствует контракту

Технически:

- сортировка списков по `(created_at DESC, id DESC)` или `(id DESC)` при seed-first проекте
- `cursor` кодируется как base64 JSON вида `{"created_at":"...","id":"..."}` или проще `{"id":"uuid"}`
- следующий курсор отдается только если есть еще записи
- для `GET /v1/public/products` можно дополнительно поддержать `offset` ради совместимости с контрактом, но если переданы и `cursor`, и `offset`, вернуть `400`

### 4.4 Транзакционная модель

- На каждый HTTP request создается `AsyncSession`.
- Для write-операций сервис работает через `async with session.begin():`.
- Репозиторий не делает `commit()` сам.
- `flush()` используется внутри сервиса, когда нужен `id` до завершения транзакции.

Это упрощает тестирование и не размазывает транзакции по слоям.

### 4.5 Реализация auth

Оптимально для тестового задания:

- один администратор из env
- JWT access token без refresh
- алгоритм `HS256`
- обязательные claims: `sub`, `type`, `exp`, `iat`

Best practice:

- хранить в env не сырой пароль, а `ADMIN_PASSWORD_HASH`
- использовать `pwdlib` или `passlib[bcrypt]` для проверки хеша
- добавить утилиту генерации хеша для локальной разработки

Если нужно упростить локальный запуск, допустим fallback на `ADMIN_PASSWORD`, но основной путь в плане фиксируем как `ADMIN_PASSWORD_HASH`.

### 4.6 Реализация S3

Выбор для прототипа:

- хранить в БД только `image_object_key` и `thumbnail_object_key`
- URL собирать на чтении
- bucket сделать публичным для локальной разработки, потому что это проще для frontend и seed
- предусмотреть fallback placeholder image, чтобы публичные `image_url` и `thumbnail_url` никогда не были `null`

При этом сервис проектируется так, чтобы позже можно было переключиться на presigned URL через конфиг:

- `S3_URL_MODE=public|presigned`
- `S3_PRESIGNED_TTL_SECONDS`
- `S3_PLACEHOLDER_IMAGE_KEY`
- `S3_PLACEHOLDER_THUMBNAIL_KEY`

### 4.7 Обработка изображений

Чтобы контракт с `thumbnail_url` был стабильно закрыт, лучше не отдавать thumbnail как копию оригинала, а действительно генерировать миниатюру.

Техническое решение:

- принимать `jpeg/png/webp`
- проверять `content-type` и фактическое содержимое через Pillow
- ограничение размера файла, например `5 MB`
- сохранять оригинал в нормализованном формате `jpeg`
- генерировать thumbnail, например `400x400`, `RGB`, `fit` с сохранением пропорций
- ключи:
  - `products/{product_id}/original/{uuid}.jpg`
  - `products/{product_id}/thumb/{uuid}.jpg`

### 4.8 Логирование и наблюдаемость

Минимальный production-oriented набор:

- structured logging в JSON или близком формате
- request id middleware
- логирование ошибок с `exc_info`
- логирование бизнес-событий: login success/fail, create/update/delete product, image upload

### 4.9 Ошибки и HTTP-коды

Нужно зафиксировать правила заранее:

- `401` для отсутствующего/битого токена или неверного логина
- `404` если продукт / seller / offer не найден
- `422` для schema validation от Pydantic/FastAPI
- `400` для семантически неверного запроса, например одновременно `cursor` и `offset`, неподдерживаемый формат курсора
- `500` только как generic fallback, без утечки внутренних деталей

### 4.10 Тестовая стратегия

Тесты не откладываются в конец, а добавляются по мере построения слоев:

- unit-тесты для чистой логики
- integration-тесты для repository/service/API с реальной PostgreSQL
- smoke-тесты для ключевых сценариев через HTTP

Оптимальная техреализация:

- `pytest`
- `pytest-asyncio`
- `httpx.AsyncClient`
- `asgi-lifespan`
- для интеграционных тестов: отдельная PostgreSQL test database в Docker/Testcontainers
- для S3-тестов: MinIO test container или отдельный test-bucket

---

## 5. Пошаговый план реализации

### Шаг 0. Инициализация проекта и базовой конфигурации

**Что делаем**

- создаем каркас FastAPI-проекта
- добавляем `pyproject.toml`
- подключаем `pydantic-settings`
- заводим `.env.example`
- настраиваем `main.py`, базовый `APIRouter`, health endpoint `/health`

**Техническая реализация**

- зависимости: `fastapi`, `uvicorn[standard]`, `sqlalchemy`, `asyncpg`, `alembic`, `pydantic-settings`, `pyjwt` или `python-jose`, `pwdlib/passlib`, `aioboto3`, `pillow`, `httpx`, `pytest`, `pytest-asyncio`
- `Settings` класс с nested-конфигом:
  - `app_env`
  - `database_url`
  - `cors_origins`
  - `jwt_secret`
  - `jwt_ttl_minutes`
  - `admin_username`
  - `admin_password_hash`
  - `s3_endpoint_url`
  - `s3_region`
  - `s3_access_key`
  - `s3_secret_key`
  - `s3_bucket`
  - `s3_public_base_url`
  - `s3_url_mode`
- `main.py` подключает middleware: CORS, request-id, exception handlers

**Зачем**

Чтобы с первого шага была устойчивая точка входа и единый механизм конфигурации.

**Зависимости**

Нет.

**Контракты**

Косвенно готовим базу для всех endpoint'ов; напрямую можно добавить `GET /health` как внутренний технический endpoint.

**Тесты на шаге**

- unit-тест загрузки `Settings` из env
- smoke-тест старта приложения и ответа `GET /health`
- тест, что без обязательных env приложение падает на старте с понятной ошибкой

---

### Шаг 1. Подключение к PostgreSQL и ORM-модели

**Что делаем**

- настраиваем `AsyncEngine`, `async_sessionmaker`
- описываем ORM-модели
- фиксируем индексы и ограничения

**Техническая реализация**

Модели:

- `Product`
  - `id UUID PK`
  - `name TEXT not null`
  - `price_amount NUMERIC(12,2) not null`
  - `price_currency VARCHAR(3) not null`
  - `stock INTEGER not null check stock >= 0`
  - `image_object_key TEXT null`
  - `thumbnail_object_key TEXT null`
  - `created_at TIMESTAMPTZ not null default now()`
  - `updated_at TIMESTAMPTZ not null default now()`
- `ProductAttribute`
  - `id UUID PK`
  - `product_id FK -> products.id ON DELETE CASCADE`
  - `key TEXT not null`
  - `value TEXT not null`
- `Seller`
  - `id UUID PK`
  - `name TEXT not null`
  - `rating NUMERIC(2,1) not null check rating between 1 and 5`
- `Offer`
  - `id UUID PK`
  - `product_id FK -> products.id ON DELETE CASCADE`
  - `seller_id FK -> sellers.id`
  - `price_amount NUMERIC(12,2) not null`
  - `price_currency VARCHAR(3) not null`
  - `delivery_date DATE not null`

Индексы:

- `products(created_at desc, id desc)` для cursor pagination
- `product_attributes(product_id)`
- `offers(product_id, delivery_date)`
- `offers(product_id, price_amount, id)`
- `offers(seller_id)`

Опционально стоит добавить `UniqueConstraint("product_id", "seller_id")` на `offers`, если хотим не допускать несколько offers одного seller для одного product. Для прототипа это допустимо и упрощает админку.

**Зачем**

Чтобы получить устойчивую и индексированную модель данных под реальные запросы API.

**Зависимости**

Шаг 0.

**Контракты**

Приложение B, все сущности backend.

**Тесты на шаге**

- integration-тест открытия `AsyncSession`
- integration-тест вставки/чтения `Product`, `Seller`, `Offer`
- тест ограничений: `stock < 0` и `rating > 5` не проходят

---

### Шаг 2. Alembic и миграции

**Что делаем**

- инициализируем Alembic
- создаем baseline migration
- настраиваем запуск миграций в контейнере и локально

**Техническая реализация**

- `alembic/env.py` подключаем к SQLAlchemy metadata
- первая миграция создает таблицы, индексы, constraints
- для `updated_at` лучше сразу заложить обновление в приложении, а не trigger'ом, чтобы не усложнять схему
- migration command в README и entrypoint:
  - `alembic upgrade head`

**Зачем**

Миграции обязательны по заданию и нужны для воспроизводимости окружения.

**Зависимости**

Шаг 1.

**Контракты**

Приложение B.

**Тесты на шаге**

- integration-тест применения миграций на пустую БД
- integration-тест rollback/upgrade в пределах одной локальной цепочки миграций
- smoke-тест контейнера: приложение стартует после `alembic upgrade head`

---

### Шаг 3. Seed-данные и тестовые изображения

**Что делаем**

- реализуем seed-скрипт
- создаем не менее 100 товаров
- создаем sellers, attributes, offers
- загружаем seed-изображения в MinIO

**Техническая реализация**

Рекомендуемый seed pipeline:

1. создать 15-20 sellers с рейтингом `1.0..5.0`
2. создать 100-150 products
3. на каждый product создать 2-6 attributes
4. на каждый product создать 2-10 offers
5. выбрать даты доставки только из диапазона текущей недели
6. сгенерировать простые изображения программно через Pillow, чтобы не хранить большую пачку бинарников в репозитории

Практичное решение для изображений:

- генерировать PNG/JPEG-заглушки с разным цветом, названием товара и размером
- загружать и оригинал, и thumbnail в MinIO
- в БД сохранять object keys

**Зачем**

Это закрывает критерии приемки и позволяет сразу тестировать infinite scroll и детализацию.

**Зависимости**

Шаг 2, Шаг 5 можно делать параллельно, но seed полноценно завершится после готовности S3-клиента.

**Контракты**

- `ProductListItem.thumbnail_url`
- `ProductDetails.image_url`
- требования к объему данных из раздела 5.2 задания

**Тесты на шаге**

- integration-тест seed: товаров >= 100
- integration-тест seed: у каждого товара 2-6 attributes и 2-10 offers
- integration-тест seed: `delivery_date` попадает на текущую неделю
- smoke-тест: у seed-продукта image URL реально отдается MinIO

---

### Шаг 4. Репозитории и SQL-запросы

**Что делаем**

- реализуем слой репозиториев
- описываем запросы под публичные и админские сценарии

**Техническая реализация**

`ProductRepository`:

- `list_public_products(limit, cursor=None, offset=None)`
- `get_public_product_details(product_id, offers_sort)`
- `list_admin_products(limit, cursor=None)`
- `get_admin_product(product_id)`
- `create_product(...)`
- `update_product(...)`
- `delete_product(...)`
- `replace_attributes(product_id, attributes)`

`SellerRepository`:

- `list_sellers()`
- `create_seller(...)`
- `get_by_id(...)`

`OfferRepository`:

- `list_product_offers(product_id)`
- `create_offer(...)`
- `update_offer(...)`
- `delete_offer(...)`
- `exists_for_product(...)`

Ключевые запросы:

- список public products:
  - `select products`
  - `left join` subquery `min(offers.delivery_date) as nearest_delivery_date`
  - сортировка для pagination
- product details:
  - отдельный запрос на product
  - отдельный запрос на attributes
  - отдельный запрос на offers + join sellers + `order by price_amount asc, id asc` или `delivery_date asc, id asc`

Почему раздельные запросы, а не один giant join:

- проще контролировать дубликаты
- проще маппить в DTO
- меньше шансов на сложные ошибки при eager loading

**Зачем**

Фиксируем слой доступа к данным и конкретные query-shape под контракт.

**Зависимости**

Шаг 1, Шаг 2.

**Контракты**

- `GET /v1/public/products`
- `GET /v1/public/products/{product_id}`
- `GET /v1/admin/products`
- `GET /v1/admin/products/{product_id}`
- `GET /v1/admin/sellers`
- `GET /v1/admin/products/{product_id}/offers`

**Тесты на шаге**

- integration-тест cursor pagination: корректный `next_cursor`, без дублей между страницами
- integration-тест public list: считается `nearest_delivery_date`
- integration-тест details: offers сортируются по `price`
- integration-тест details: offers сортируются по `delivery_date`
- integration-тест `delete product` удаляет attributes и offers каскадно

---

### Шаг 5. S3-клиент и работа с MinIO

**Что делаем**

- создаем S3 integration layer
- реализуем upload/delete/build_url
- добавляем гарантированное наличие bucket

**Техническая реализация**

Интерфейс `S3Client`:

- `ensure_bucket_exists()`
- `upload_bytes(key, content, content_type)`
- `delete_object(key)`
- `build_public_url(key)`
- `build_presigned_url(key, expires_in)`

Практичное решение:

- использовать `aioboto3` для единообразного async-стека
- bucket создавать в startup/lifespan, если не существует
- если выбран public mode, сразу настраивать bucket policy на `GetObject`

Важно для надежности:

- upload оригинала и thumbnail выполнять до фиксации транзакции БД
- если upload второго файла не удался, удалить первый и вернуть ошибку
- при удалении товара удаление S3-объектов делать best-effort после успешного удаления записи из БД; не ломать `204`, если S3 cleanup не удался, но писать warning в лог

**Зачем**

Без этого не закрывается обязательный сценарий с изображениями и URL для frontend.

**Зависимости**

Шаг 0.

**Контракты**

- `POST /v1/admin/products/{product_id}/image`
- поля `image_url`, `thumbnail_url`, `thumbnail_url` в `ProductListItem`

**Тесты на шаге**

- integration-тест `ensure_bucket_exists`
- integration-тест `upload_bytes` + последующее чтение объекта по URL
- integration-тест генерации presigned/public URL
- тест rollback-поведения при частичном сбое upload двух файлов

---

### Шаг 6. Pydantic-схемы, DTO и валидация

**Что делаем**

- создаем все request/response схемы
- фиксируем маппинг доменных объектов в API DTO
- добавляем кастомные валидаторы

**Техническая реализация**

Решения:

- `Money.amount` в коде хранить как `Decimal`, а в JSON отдавать как число, сохраняя 2 знака после запятой
- `currency` валидировать как uppercase string длины 3
- `offers_sort` оформить как `Enum`
- `UUID` в коде можно хранить типом `UUID`, в API сериализовать строкой
- для `AdminProductUpdate` использовать частичную схему, где все поля optional

Полезные validations:

- `name` не пустой, trim whitespace
- `attributes[].key/value` не пустые
- `stock >= 0`
- `rating in [1, 5]`
- `price.amount > 0`

**Зачем**

Чтобы форматы строго соответствовали контракту, а неявные ошибки отлавливались до сервиса.

**Зависимости**

Шаг 0.

**Контракты**

Все `components/schemas` из Приложения A.

**Тесты на шаге**

- unit-тест сериализации `Money`
- unit-тест валидации currency/rating/stock
- unit-тест `AdminProductUpdate`, где отсутствующие поля не перетирают состояние
- unit-тест формата `ErrorResponse`

---

### Шаг 7. Auth service и security dependencies

**Что делаем**

- реализуем login
- делаем dependency для проверки bearer-токена
- интегрируем security в admin router'ы

**Техническая реализация**

`AuthService`:

- `login(username, password) -> access_token`
- `verify_access_token(token) -> AdminPrincipal`

Алгоритм:

1. сравнить `username`
2. проверить пароль по hash
3. собрать JWT с `sub=admin`, `type=access`, `exp`
4. вернуть `{access_token, token_type: "bearer"}`

Security dependency:

- вытащить `Authorization: Bearer ...`
- провалидировать signature, `type`, `exp`
- при ошибке выбросить domain exception `UnauthorizedError`

**Зачем**

Это обязательный слой защиты всей админки.

**Зависимости**

Шаг 0, Шаг 6.

**Контракты**

- `POST /v1/admin/auth/login`
- `AdminBearerAuth` на admin endpoint'ах

**Тесты на шаге**

- unit-тест генерации JWT
- unit-тест reject просроченного токена
- integration-тест логина с корректными credentials
- integration-тест `401` на неверный пароль
- integration-тест `401` на admin endpoint без токена

---

### Шаг 8. Сервисный слой и бизнес-правила

**Что делаем**

- реализуем orchestration между repositories, S3 и auth
- определяем бизнес-правила обновления сущностей

**Техническая реализация**

`PublicCatalogService`:

- `list_products(...)`
- `get_product_details(product_id, offers_sort)`

`AdminProductService`:

- `create_product(payload)`
- `update_product(product_id, payload)`
- `delete_product(product_id)`
- `upload_image(product_id, file)`

`AdminSellerService`:

- `list_sellers()`
- `create_seller(payload)`

`AdminOfferService`:

- `list_offers(product_id)`
- `create_offer(product_id, payload)`
- `update_offer(offer_id, payload)`
- `delete_offer(offer_id)`

Зафиксированные правила:

- `PUT /admin/products/{id}` обновляет только переданные поля
- если `attributes` переданы, то список атрибутов заменяется целиком
- при создании offer проверяем существование `product` и `seller`
- при обновлении offer проверяем, что новый `seller_id`, если передан, существует
- при удалении продукта каскадно удаляются offers и attributes на уровне БД
- S3 cleanup при удалении продукта делается best-effort

**Зачем**

Именно сервисный слой делает реализацию предсказуемой и тестируемой, а не превращает роуты в «толстые» handlers.

**Зависимости**

Шаг 4, Шаг 5, Шаг 6, Шаг 7.

**Контракты**

Все публичные и админские операции.

**Тесты на шаге**

- unit-тест `AdminProductService.update_product` с replacement атрибутов
- unit-тест `create_offer`, когда seller не существует -> `NotFound`
- unit-тест `upload_image`: вызываются upload original + upload thumbnail + update product
- integration-тест транзакционности: ошибка после `flush` не оставляет «битый» продукт

---

### Шаг 9. Публичные endpoint'ы

**Что делаем**

- реализуем public router
- подключаем схемы, dependencies и handlers

**Техническая реализация**

`GET /v1/public/products`

- query params: `limit`, `cursor`, `offset`
- если переданы одновременно `cursor` и `offset` -> `400`
- сервис возвращает `{items, next_cursor}`
- `thumbnail_url` всегда заполнен

`GET /v1/public/products/{product_id}`

- path param `product_id`
- query `offers_sort`
- response: `ProductDetails`

DTO mapping:

- list item price берется из `products.price_*`
- `nearest_delivery_date` берется из агрегата по offers
- details offers содержат вложенный `seller`
- если у продукта нет собственного изображения, public API возвращает placeholder URL из конфигурации/MinIO

**Зачем**

Это основной user-facing API для витрины.

**Зависимости**

Шаг 4, Шаг 6, Шаг 8.

**Контракты**

- `GET /v1/public/products`
- `GET /v1/public/products/{product_id}`

**Тесты на шаге**

- smoke-тест `GET /v1/public/products` -> `200`, есть `items`, `next_cursor`
- smoke-тест `GET /v1/public/products/{product_id}` -> `200`, есть `attributes`, `offers`
- integration-тест `400` при `cursor + offset`
- integration-тест `404` для несуществующего `product_id`
- integration-тест корректной сортировки `offers_sort=delivery_date`
- integration-тест fallback placeholder URL для продукта без собственного изображения

---

### Шаг 10. Админские endpoint'ы: auth, products, image

**Что делаем**

- реализуем login endpoint
- реализуем CRUD товаров
- реализуем upload product image

**Техническая реализация**

`POST /v1/admin/auth/login`

- body: `AdminLoginRequest`
- success -> `200`
- invalid credentials -> `401`

`GET /v1/admin/products`

- cursor pagination
- возвращает `AdminProductResponse[]`

`POST /v1/admin/products`

- создает product
- если переданы `attributes`, создает их в той же транзакции
- response `201`

`GET /v1/admin/products/{product_id}`

- возвращает текущий state продукта и attributes

`PUT /v1/admin/products/{product_id}`

- обновляет scalar fields
- если `attributes` присутствуют, заменяет их целиком

`DELETE /v1/admin/products/{product_id}`

- response `204`

`POST /v1/admin/products/{product_id}/image`

- принимает `UploadFile`
- проверяет content-type и размер
- генерирует original + thumbnail
- загружает в S3
- обновляет object keys в БД
- возвращает `{image_url, thumbnail_url}`

**Зачем**

Это самый большой кусок обязательной админской функциональности из задания.

**Зависимости**

Шаг 5, Шаг 6, Шаг 7, Шаг 8.

**Контракты**

- `POST /v1/admin/auth/login`
- `GET/POST /v1/admin/products`
- `GET/PUT/DELETE /v1/admin/products/{product_id}`
- `POST /v1/admin/products/{product_id}/image`

**Тесты на шаге**

- smoke-тест login -> `200`
- smoke-тест create product -> `201`
- integration-тест unauthorized на любой admin products endpoint без токена -> `401`
- integration-тест `PUT product` меняет только переданные поля
- integration-тест `DELETE product` -> `204` и продукт затем не находится
- integration-тест upload image -> `200`, URL доступны, object keys обновлены в БД
- integration-тест upload image invalid mime -> `422` или `400` по выбранному правилу

---

### Шаг 11. Админские endpoint'ы: sellers и offers

**Что делаем**

- реализуем список и создание sellers
- реализуем список, создание, обновление и удаление offers

**Техническая реализация**

`GET /v1/admin/sellers`

- просто возвращает список sellers без пагинации, потому что контракт ее не требует

`POST /v1/admin/sellers`

- создает seller
- валидирует `rating`

`GET /v1/admin/products/{product_id}/offers`

- проверяет существование продукта
- возвращает offers для товара

`POST /v1/admin/products/{product_id}/offers`

- создает offer для товара
- seller должен существовать

`PUT /v1/admin/offers/{offer_id}`

- частично обновляет поля

`DELETE /v1/admin/offers/{offer_id}`

- удаляет offer, response `204`

**Зачем**

Эти endpoint'ы обязательны по контракту и нужны админке для управления предложениями продавцов.

**Зависимости**

Шаг 4, Шаг 6, Шаг 7, Шаг 8.

**Контракты**

- `GET/POST /v1/admin/sellers`
- `GET/POST /v1/admin/products/{product_id}/offers`
- `PUT/DELETE /v1/admin/offers/{offer_id}`

**Тесты на шаге**

- smoke-тест `GET /v1/admin/sellers` с токеном -> `200`
- integration-тест `POST /v1/admin/sellers` -> `201`
- integration-тест `POST offer` с несуществующим `seller_id` -> `404`
- integration-тест `PUT offer` меняет price и/или delivery_date
- integration-тест `DELETE offer` -> `204` и offer затем не находится

---

### Шаг 12. Единая обработка ошибок, CORS и middleware

**Что делаем**

- подключаем централизованный error mapping
- настраиваем CORS
- добавляем request-id и базовое логирование запросов

**Техническая реализация**

Domain exceptions:

- `NotFoundError`
- `UnauthorizedError`
- `BadRequestError`
- `ConflictError` при необходимости

Exception handlers:

- domain exceptions -> `ErrorResponse`
- `RequestValidationError` -> `422`
- unknown exception -> `500`

CORS:

- origins из env
- для локального dev разрешить frontend origin, например `http://localhost:5173`

Middleware:

- request id через `X-Request-ID`
- лог начала/окончания запроса, status code, latency

**Зачем**

Без этого API будет формально работать, но останется хрупким и неудобным для frontend и отладки.

**Зависимости**

Шаг 0, Шаг 6, Шаг 7, Шаг 9, Шаг 10, Шаг 11.

**Контракты**

`ErrorResponse`, а также требования задания по CORS и корректным HTTP status.

**Тесты на шаге**

- integration-тест формата `ErrorResponse` для `404`
- integration-тест `401` с битым токеном
- integration-тест CORS preflight `OPTIONS`
- integration-тест, что `RequestValidationError` сериализуется предсказуемо

---

### Шаг 13. Финальный регрессионный набор и test pyramid

**Что делаем**

- собираем уже написанные тесты в устойчивый регрессионный набор
- добавляем минимальные smoke-сценарии из задания как отдельную категорию
- фиксируем команды запуска тестов

**Техническая реализация**

Разделение:

- `tests/unit` для security, validators, services
- `tests/integration` для repository и API поверх тестовой БД и test MinIO
- `tests/smoke` для 3 ключевых сценариев задания:
  - list products
  - product details
  - admin login

Команды:

- `pytest tests/unit`
- `pytest tests/integration`
- `pytest tests/smoke`

Если время ограничено, приоритет тестов:

1. public list
2. product details
3. admin login
4. create/update/delete product
5. upload image

**Зачем**

Требование задания про smoke-тесты должно быть видно не только в конце документа, а как часть целостной стратегии качества.

**Зависимости**

Все предыдущие шаги.

**Контракты**

Все ключевые контрактные операции.

**Тесты на шаге**

- прогон полного `smoke` набора
- прогон полного `integration` набора
- фиксация минимального покрытия по критическим сценариям

---

### Шаг 14. Docker, запуск и эксплуатационные детали

**Что делаем**

- готовим Dockerfile
- готовим entrypoint/command для миграций и старта
- документируем запуск

**Техническая реализация**

Docker:

- образ на `python:3.12-slim`
- установка зависимостей через `pip`/`uv`
- рабочая директория `/app`
- запуск `uvicorn app.main:app --host 0.0.0.0 --port 8000`

Startup strategy:

- миграции лучше не прятать в `app startup`, а запускать явно командой контейнера или отдельным init-step
- bucket existence можно проверять в lifespan приложения

README и `.env.example` должны содержать:

- список env-переменных
- как поднять БД и MinIO
- как прогнать миграции
- как выполнить seed
- как запустить backend
- как прогнать тесты

**Зачем**

Это нужно для критерия «клонируется и запускается».

**Зависимости**

Шаг 0, Шаг 2, Шаг 3, Шаг 13.

**Контракты**

Косвенно все HTTP endpoint'ы должны быть доступны на `http://localhost:8000`.

**Тесты на шаге**

- smoke-тест запуска контейнера backend
- smoke-тест доступности `/health` после старта контейнера
- smoke-тест полного сценария: миграции -> seed -> `GET /v1/public/products`

---

## 6. Сводка покрытия контрактов по шагам

| Контракт | Где реализуется |
|----------|-----------------|
| `GET /v1/public/products` | шаги 4, 6, 8, 9, 12, 13 |
| `GET /v1/public/products/{product_id}` | шаги 4, 6, 8, 9, 12, 13 |
| `POST /v1/admin/auth/login` | шаги 6, 7, 10, 12, 13 |
| `GET/POST /v1/admin/products` | шаги 4, 6, 8, 10, 12, 13 |
| `GET/PUT/DELETE /v1/admin/products/{product_id}` | шаги 4, 6, 8, 10, 12, 13 |
| `POST /v1/admin/products/{product_id}/image` | шаги 5, 8, 10, 12, 13 |
| `GET/POST /v1/admin/sellers` | шаги 4, 6, 8, 11, 12, 13 |
| `GET/POST /v1/admin/products/{product_id}/offers` | шаги 4, 6, 8, 11, 12, 13 |
| `PUT/DELETE /v1/admin/offers/{offer_id}` | шаги 4, 6, 8, 11, 12, 13 |
| Приложение B: схема данных | шаги 1, 2, 3, 4 |

---

## 7. Риски и неоднозначности

| Вопрос | Выбранное решение | Почему |
|--------|-------------------|--------|
| `cursor` или `offset` | основной вариант `cursor`, `offset` поддерживаем только в public при необходимости | лучше для infinite scroll |
| Публичный bucket или presigned URL | по умолчанию public bucket, переключаемо через env | проще для прототипа, легко развивать дальше |
| Что делать с `thumbnail_url` | генерировать реальный thumbnail через Pillow | контракт закрывается стабильно и без костылей |
| Где хранить пароль админа | `ADMIN_PASSWORD_HASH` | безопаснее plain password |
| Как считать `nearest_delivery_date` | агрегацией `MIN(offers.delivery_date)` на чтении | меньше риска рассинхронизации |
| Удалять ли S3-файлы при удалении товара | yes, best-effort post-delete cleanup | не блокируем пользовательский сценарий из-за S3 |
| Нужен ли отдельный seller CRUD beyond contract | нет, только list/create | это максимум, требуемый контрактом |

---

## 8. Финальная проверка полноты плана

План покрывает:

- все backend-требования из разделов 4.1, 4.2, 4.3, 5.1, 5.2, 5.3, 5.4, 5.5 задания
- все обязательные сущности и поля из Приложения B
- все endpoint'ы, схемы и коды ответов из Приложения A
- все сквозные backend-аспекты, которых не хватает в самом задании, но которые нужны для качественной реализации:
  - структура слоев
  - транзакции
  - индексы
  - auth implementation
  - image processing
  - logging
  - middleware
  - тестовая стратегия по шагам

Итоговый рекомендуемый порядок выполнения:

`0 -> 1 -> 2 -> 5 -> 3 -> 4 -> 6 -> 7 -> 8 -> 9 -> 10 -> 11 -> 12 -> 13 -> 14`

Причина такого порядка:

- S3-интеграцию лучше подготовить до финального seed
- схемы и auth стоит сделать до сборки admin API
- тесты появляются на каждом шаге, а не отдельным хвостом в конце
