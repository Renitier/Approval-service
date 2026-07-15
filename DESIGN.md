# DESIGN.md — approval-service

## Границы сервиса

Сервис отвечает только за жизненный цикл заявок на согласование:

- создание заявки с привязкой к внешнему источнику (`sourceType` + `sourceId`);
- хранение списка реviewer'ов как внешних `user_id`;
- переходы состояния: `pending` → `approved` | `rejected` | `cancelled`;
- audit trail каждого изменения;
- запись доменных событий в outbox для последующей публикации.

**Вне scope:** пользователи, workspace, публикации, сценарии, медиа, реальная аутентификация, доставка событий во внешние брокеры.

## Модель данных

```
approval_requests
  id, workspace_id, source_type, source_id, title, description
  status, created_by_user_id, idempotency_key, created_at, updated_at

approval_request_reviewers
  request_id, reviewer_user_id

approval_audit_entries
  request_id, action, actor_user_id, details, created_at

outbox_events
  event_type, aggregate_id, workspace_id, payload, created_at, published_at
```

### Состояния заявки

| Status | Final? | Описание |
|--------|--------|----------|
| pending | no | Ожидает решения |
| approved | yes | Согласовано |
| rejected | yes | Отклонено |
| cancelled | yes | Отменено автором/инициатором |

Финальное состояние необратимо на уровне API (`409 Conflict`).

## Изоляция workspace

- Все запросы scoped по `{workspace_id}` в URL.
- Auth-заглушка содержит `workspace_id`; при несовпадении с path — `403`.
- Выборки и изменения фильтруются по `workspace_id` в БД; заявка из другого workspace возвращает `404`.

## Идемпотентность

- Заголовок `Idempotency-Key` на POST create.
- Уникальный индекс `(workspace_id, idempotency_key)`.
- Повторный запрос возвращает существующую заявку (тот же `id`, без второй записи и без второго outbox-события).

## Audit trail

Каждое успешное изменение пишет запись в `approval_audit_entries`:

| action | actor | details |
|--------|-------|---------|
| created | creator | JSON: title, source_id |
| approved | decider | JSON: comment (optional) |
| rejected | decider | JSON: reason |
| cancelled | canceller | JSON: reason |

Audit возвращается в теле заявки (`auditTrail`), упорядочен по времени.

## События и интеграции

Используется transactional outbox:

| event_type | Когда |
|------------|-------|
| `approval_request.created` | После создания |
| `approval_request.approved` | После approve |
| `approval_request.rejected` | После reject |
| `approval_request.cancelled` | После cancel |

Payload содержит только публичные поля: `request_id`, `workspace_id`, `source_type`, `source_id`, `status`, доменные детали (comment/reason), `occurred_at`. Секреты, email, signed URLs и provider payloads не включаются.

Отдельный worker (не реализован) может читать `outbox_events WHERE published_at IS NULL`, публиковать в Kafka/NATS и проставлять `published_at`.

## Auth (заглушка)

Заголовок `X-Auth-Context` (JSON):

```json
{
  "workspace_id": "ws_1",
  "user_id": "usr_1",
  "actions": ["approval:read", "approval:create"]
}
```

Permissions: `approval:read`, `approval:create`, `approval:decide`, `approval:cancel`.

## Известные компромиссы

1. **Auth-заглушка** — доверяет заголовку; для prod нужен gateway/JWT validation.
2. **Outbox без publisher** — события пишутся, но не отправляются; worker — следующий шаг интеграции.
3. **Reviewers как список ID** — нет проверки, что reviewer существует или принадлежит workspace (это зона внешних сервисов).
4. **Approve/reject без quorum** — одно решение любого пользователя с `approval:decide` финализирует заявку; multi-approval можно добавить отдельной политикой.
5. **SQLite в локальном режиме** — удобен для dev/test; prod предполагает PostgreSQL через Docker Compose.
6. **Idempotency только на create** — повтор approve/reject не идемпотентен (возвращает 409 после первого решения).
