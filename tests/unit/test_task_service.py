import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

import pytest

from app.models.task import TaskPriority, TaskStatus
from app.schemas.task import TaskCreate
from app.services.task_service import TaskCannotBeCancelledError, TaskService


@dataclass
class FakeTask:
    id: uuid.UUID
    title: str
    description: str | None
    priority: TaskPriority
    status: TaskStatus
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: str | None = None
    error: str | None = None


class FakeRepository:
    def __init__(self):
        self.tasks: dict[uuid.UUID, FakeTask] = {}

    async def create(self, data: TaskCreate):
        task = FakeTask(
            id=uuid.uuid4(),
            title=data.title,
            description=data.description,
            priority=data.priority,
            status=TaskStatus.NEW,
            created_at=datetime.now(timezone.utc),
        )
        self.tasks[task.id] = task
        return task

    async def get(self, task_id):
        return self.tasks.get(task_id)

    async def set_pending(self, task_id):
        self.tasks[task_id].status = TaskStatus.PENDING
        return self.tasks[task_id]

    async def list(self, **kwargs):
        return list(self.tasks.values())

    async def cancel(self, task_id):
        task = self.tasks[task_id]
        task.status = TaskStatus.CANCELLED
        return task


class FakePublisher:
    def __init__(self):
        self.messages = []

    async def publish_task(self, task_id, priority):
        self.messages.append((task_id, priority))


@pytest.mark.asyncio
async def test_create_publishes_and_sets_pending():
    repo = FakeRepository()
    publisher = FakePublisher()
    service = TaskService(repo, publisher)

    task = await service.create(TaskCreate(title="test", priority=TaskPriority.HIGH))

    assert task.status == TaskStatus.PENDING
    assert publisher.messages == [(task.id, TaskPriority.HIGH)]


@pytest.mark.asyncio
async def test_completed_task_cannot_be_cancelled():
    repo = FakeRepository()
    publisher = FakePublisher()
    service = TaskService(repo, publisher)
    task = await repo.create(TaskCreate(title="done"))
    task.status = TaskStatus.COMPLETED

    with pytest.raises(TaskCannotBeCancelledError):
        await service.cancel(task.id)
