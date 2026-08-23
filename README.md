# Async Task Service

Сервис для создания и асинхронной обработки задач.

## Стек

* Python 3.12
* FastAPI
* PostgreSQL
* SQLAlchemy
* Alembic
* RabbitMQ
* aio-pika
* Docker / Docker Compose
* Pytest

## Возможности

* создание задач через REST API;
* асинхронная обработка через RabbitMQ;
* параллельная обработка нескольких задач;
* приоритеты `LOW`, `MEDIUM`, `HIGH`;
* хранение состояния задач в PostgreSQL;
* фильтрация и пагинация списка задач;
* отмена задач;
* миграции базы данных через Alembic;
* Swagger / OpenAPI документация.

## Статусы задач

* `NEW` — задача создана;
* `PENDING` — ожидает обработки;
* `IN_PROGRESS` — выполняется worker;
* `COMPLETED` — успешно завершена;
* `FAILED` — завершена с ошибкой;
* `CANCELLED` — отменена.

## Запуск

Создать `.env` из примера:

```bash
cp .env.example .env
```

Запустить сервисы:

```bash
docker compose up --build
```

После запуска:

* API: `http://localhost:8000`
* Swagger: `http://localhost:8000/docs`
* RabbitMQ Management: `http://localhost:15672`

Для RabbitMQ Management по умолчанию:

```text
guest / guest
```

## API

```text
POST   /api/v1/tasks
GET    /api/v1/tasks
GET    /api/v1/tasks/{task_id}
GET    /api/v1/tasks/{task_id}/status
DELETE /api/v1/tasks/{task_id}
GET    /health
```

### Создание задачи

```json
{
  "title": "Test task",
  "description": "Task description",
  "priority": "MEDIUM"
}
```

После создания задача публикуется в RabbitMQ и переходит в статус `PENDING`.

Worker получает сообщение из очереди, переводит задачу в `IN_PROGRESS`, выполняет обработку и сохраняет результат в PostgreSQL.

### Фильтрация и пагинация

Список задач можно фильтровать по статусу и приоритету:

```text
GET /api/v1/tasks?status=PENDING&priority=HIGH&offset=0&limit=20
```

Параметры:

* `status` — фильтр по статусу;
* `priority` — фильтр по приоритету;
* `offset` — смещение;
* `limit` — количество записей, от 1 до 100.

## Параллельная обработка

Количество одновременно обрабатываемых задач задаётся переменной окружения:

```text
WORKER_CONCURRENCY=4
```

Приоритеты задач передаются в RabbitMQ и влияют на порядок получения сообщений worker'ом.

## Миграции

При запуске через Docker Compose миграции применяются автоматически.

Для ручного запуска:

```bash
alembic upgrade head
```

## Тесты

Запуск тестов:

```bash
pytest -v
```

В проекте есть unit- и integration-тесты.

## Структура проекта

```text
app/                код приложения
alembic/            миграции базы данных
tests/              unit и integration тесты
.env.example        пример конфигурации
Dockerfile          образ приложения
docker-compose.yml  локальное окружение
requirements.txt    зависимости Python
pytest.ini          конфигурация pytest
```
