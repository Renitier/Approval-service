# Approval Service

Backend-сервис для согласования контента перед публикацией. Внешние сущности (публикации, сценарии, пользователи) передаются только как идентификаторы.

## Стек

- Python 3.12, FastAPI
- PostgreSQL (Docker) / SQLite (локально без Docker)
- SQLAlchemy 2 + Alembic
- pytest

## Быстрый старт (Docker)

```bash
docker compose up --build
```

API: http://localhost:8000  
Swagger: http://localhost:8000/docs

## Локальный запуск без Docker

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux/macOS

pip install -r requirements.txt
set DATABASE_URL=sqlite:///./approval_service.db   # Windows cmd
# export DATABASE_URL=sqlite:///./approval_service.db

alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

## Тесты

```bash
pip install -r requirements.txt
pytest -v
```

## Auth-заглушка

Для локальной разработки каждый запрос должен содержать заголовок `X-Auth-Context` с JSON:

```json
{
  "workspace_id": "ws_1",
  "user_id": "usr_1",
  "actions": ["approval:read", "approval:create", "approval:decide", "approval:cancel"]
}
```

| Действие | Permission | Когда нужно |
|----------|------------|-------------|
| Чтение заявок | `approval:read` | GET-эндпоинты |
| Создание заявки | `approval:create` | POST create |
| Approve / Reject | `approval:decide` | POST approve, reject |
| Cancel | `approval:cancel` | POST cancel |

`workspace_id` в заголовке должен совпадать с `{workspace_id}` в URL, иначе вернётся `403`.

### Пример запроса

```bash
curl -X POST "http://localhost:8000/api/v1/workspaces/ws_1/approval-requests" ^
  -H "Content-Type: application/json" ^
  -H "X-Auth-Context: {\"workspace_id\":\"ws_1\",\"user_id\":\"usr_1\",\"actions\":[\"approval:create\",\"approval:read\"]}" ^
  -H "Idempotency-Key: create-pub-123" ^
  -d "{\"sourceType\":\"publication\",\"sourceId\":\"pub_123\",\"title\":\"Instagram reel draft\",\"description\":\"Needs final approval\",\"reviewerUserIds\":[\"usr_1\",\"usr_2\"]}"
```

## HTTP API

| Method | Path | Описание |
|--------|------|----------|
| GET | `/health` | Liveness |
| GET | `/ready` | Readiness (проверка БД) |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests` | Создать заявку |
| GET | `/api/v1/workspaces/{workspace_id}/approval-requests` | Список заявок |
| GET | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}` | Одна заявка |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/approve` | Согласовать |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/reject` | Отклонить |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/cancel` | Отменить |

### Идемпотентность

При создании заявки передайте заголовок `Idempotency-Key`. Повторный запрос с тем же ключом в рамках workspace вернёт уже созданную заявку без дубля.

### Финальные состояния

После `approved`, `rejected` или `cancelled` повторное решение вернёт `409 Conflict`.

## Переменные окружения

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `sqlite:///./approval_service.db` | SQLAlchemy URL |

См. `.env.example`.

## Структура проекта

```
app/           — приложение FastAPI
alembic/       — миграции
tests/         — автотесты
DESIGN.md      — архитектурные решения
```
