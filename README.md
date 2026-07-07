# approval-service

Бэкенд согласования контента. Управляет заявками на согласование (approval
requests): создание, просмотр, решение (approve / reject / cancel). Внешние
сущности (публикации, пользователи, воркспейсы) передаются как непрозрачные ID —
соседние сервисы здесь **не** реализуются.

## Что это

- Изоляция по воркспейсам: каждый запрос к БД фильтруется по `workspace_id`,
  чужие заявки отдают **404** (не 403 — чтобы не раскрывать существование).
- Конечный автомат статусов: `pending → approved|rejected|cancelled`. Терминальные
  статусы неизменяемы; повторный переход → **409**.
- Идемпотентность: заголовок `Idempotency-Key` защищает создание и решения от
  дублей при ретраях.
- Аудит: ровно одна строка `audit_log` на каждую успешную мутацию, в одной
  транзакции с изменением.
- Transactional outbox: событие пишется атомарно с изменением состояния; полезная
  нагрузка редактирована (только безопасные поля).

Подробности архитектуры — в [DESIGN.md](DESIGN.md).

## Стек

Python 3.12 · FastAPI · SQLAlchemy 2 (async) + asyncpg · Alembic · Pydantic v2 ·
PostgreSQL 16 · structlog · pytest. Для тестов — SQLite in-memory.

## Быстрый старт (Docker)

```bash
cp .env.example .env      # при необходимости поправьте креды
make up                   # поднимет postgres + api, миграции применятся автоматически
curl localhost:8000/health
```

`make up` = `docker compose up --build -d`. Контейнер API на старте выполняет
`alembic upgrade head` (см. `docker-entrypoint.sh`), затем запускает uvicorn на
порту 8000.

## Локальный запуск (без Docker)

```bash
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
make install          # pip install -e ".[dev]"
make migrate          # применить миграции к DATABASE_URL (нужен запущенный postgres)
uvicorn app.main:app --reload
```

## Переменные окружения

| Переменная      | По умолчанию                                                        | Назначение                                  |
|-----------------|--------------------------------------------------------------------|---------------------------------------------|
| `DATABASE_URL`  | `postgresql+asyncpg://approval:approval@localhost:5432/approval`    | Async-URL SQLAlchemy                        |
| `LOG_LEVEL`     | `INFO`                                                              | Уровень логирования                         |
| `ENV`           | `local`                                                            | Имя окружения (в логах)                      |
| `APP_NAME`      | `approval-service`                                                  | Имя приложения                              |

В docker-compose креды postgres задаются через `POSTGRES_USER/PASSWORD/DB`.

## Аутентификация (stub)

Реального IdP нет. Доверяем заголовкам (только для локального контура):

| Заголовок          | Значение                                                        |
|--------------------|-----------------------------------------------------------------|
| `X-Workspace-Id`   | должен совпадать с `{workspace_id}` в пути, иначе **403**        |
| `X-User-Id`        | id актора (идёт в `created_by` / `actor_user_id`)               |
| `X-Actions`        | список скоупов через запятую, напр. `approval:read,approval:create` |

Отсутствие/пустота заголовков на защищённом маршруте → **401**.

Карта скоупов:

| Скоуп              | Маршруты                        |
|--------------------|---------------------------------|
| `approval:read`    | GET list, GET one               |
| `approval:create`  | POST create                     |
| `approval:decide`  | approve, reject                 |
| `approval:cancel`  | cancel                          |

## Примеры curl

Базовый путь: `/api/v1/workspaces/{workspace_id}/approval-requests`.

Создать (нужен `Idempotency-Key`):

```bash
curl -X POST localhost:8000/api/v1/workspaces/ws_1/approval-requests \
  -H 'X-Workspace-Id: ws_1' -H 'X-User-Id: usr_1' \
  -H 'X-Actions: approval:create' \
  -H 'Idempotency-Key: 11111111-1111-1111-1111-111111111111' \
  -H 'Content-Type: application/json' \
  -d '{"sourceType":"publication","sourceId":"pub_123",
       "title":"Instagram reel draft","description":"Needs final approval",
       "reviewerUserIds":["usr_1","usr_2"]}'
```

Список / одна заявка:

```bash
curl localhost:8000/api/v1/workspaces/ws_1/approval-requests \
  -H 'X-Workspace-Id: ws_1' -H 'X-User-Id: usr_1' -H 'X-Actions: approval:read'

curl localhost:8000/api/v1/workspaces/ws_1/approval-requests/{id} \
  -H 'X-Workspace-Id: ws_1' -H 'X-User-Id: usr_1' -H 'X-Actions: approval:read'
```

Решения:

```bash
curl -X POST localhost:8000/api/v1/workspaces/ws_1/approval-requests/{id}/approve \
  -H 'X-Workspace-Id: ws_1' -H 'X-User-Id: usr_9' -H 'X-Actions: approval:decide' \
  -H 'Content-Type: application/json' -d '{"comment":"Approved"}'

curl -X POST localhost:8000/api/v1/workspaces/ws_1/approval-requests/{id}/reject \
  -H 'X-Workspace-Id: ws_1' -H 'X-User-Id: usr_9' -H 'X-Actions: approval:decide' \
  -H 'Content-Type: application/json' -d '{"reason":"Brand tone is wrong"}'

curl -X POST localhost:8000/api/v1/workspaces/ws_1/approval-requests/{id}/cancel \
  -H 'X-Workspace-Id: ws_1' -H 'X-User-Id: usr_9' -H 'X-Actions: approval:cancel' \
  -H 'Content-Type: application/json' -d '{"reason":"Draft was removed"}'
```

Формат ошибки (единый):

```json
{ "error": { "code": "conflict", "message": "...", "details": {} } }
```

Коды: `unauthorized` 401, `forbidden` 403, `not_found` 404,
`validation_error` 422 (и 400 при отсутствии `Idempotency-Key` на создании),
`conflict` 409, `idempotency_conflict` 409.

## Тесты и качество

```bash
make test     # pytest (SQLite in-memory, httpx.AsyncClient)
make lint     # ruff + mypy
```

Покрытие тестами: изоляция воркспейсов, идемпотентность (та же/другая нагрузка),
конечный автомат (все терминальные→X = 409), авторизация (401/403), аудит,
outbox с редактированной нагрузкой, редакция логов/ответов.
