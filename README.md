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

* создание задач;
* получение списка задач;
* получение задачи по ID;
* получение статуса задачи;
* отмена ожидающей задачи;
* асинхронная обработка задач через RabbitMQ;
* хранение состояния задач в PostgreSQL;
* health-check endpoint;
* Swagger API documentation.

## Статусы задач

Задача может находиться в одном из состояний:

* `PENDING` — ожидает обработки;
* `RUNNING` — обрабатывается worker;
* `COMPLETED` — успешно выполнена;
* `FAILED` — завершена с ошибкой;
* `CANCELLED` — отменена.

## Запуск

Создать файл `.env` из примера:

```bash
cp .env.example .env
```

Запустить приложение:

```bash
docker compose up --build
```

После запуска API будет доступно по адресу:

```text
http://localhost:8000
```

Swagger:

```text
http://localhost:8000/docs
```

RabbitMQ Management:

```text
http://localhost:15672
```

Стандартные данные для входа RabbitMQ:

```text
guest / guest
```

## API

Основные endpoints:

```text
POST   /api/v1/tasks
GET    /api/v1/tasks
GET    /api/v1/tasks/{task_id}
GET    /api/v1/tasks/{task_id}/status
DELETE /api/v1/tasks/{task_id}
GET    /health
```

### Создание задачи

Пример:

```json
{
  "title": "Test task",
  "description": "Task description",
  "priority": "MEDIUM"
}
```

После создания задача получает статус `PENDING` и отправляется в очередь RabbitMQ.

Worker получает сообщение из очереди, переводит задачу в `RUNNING` и после обработки сохраняет результат в PostgreSQL.

## Миграции

Миграции базы данных выполняются через Alembic.

При запуске через Docker Compose они применяются автоматически:

```bash
alembic upgrade head
```

## Тесты

Для локального запуска тестов:

```bash
pytest -v
```

В проекте присутствуют unit и integration тесты.

## Структура

```text
app/                приложение
alembic/            миграции базы данных
tests/              автоматические тесты
.env.example        пример переменных окружения
Dockerfile          Docker-образ приложения
docker-compose.yml  запуск сервисов
requirements.txt    Python-зависимости
```
