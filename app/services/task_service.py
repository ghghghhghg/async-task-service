import uuid
from typing import Protocol

from app.models.task import Task, TaskPriority, TaskStatus
from app.repositories.task import TaskRepository
from app.schemas.task import TaskCreate


class TaskPublisher(Protocol):
    async def publish_task(self, task_id: uuid.UUID, priority: TaskPriority) -> None: ...


class TaskNotFoundError(Exception):
    pass


class TaskCannotBeCancelledError(Exception):
    pass


class TaskQueueError(Exception):
    pass


class TaskService:
    def __init__(self, repository: TaskRepository, publisher: TaskPublisher):
        self.repository = repository
        self.publisher = publisher

    async def create(self, data: TaskCreate) -> Task:
        task = await self.repository.create(data)
        try:
            await self.publisher.publish_task(task.id, task.priority)
        except Exception as exc:
            raise TaskQueueError from exc
        pending = await self.repository.set_pending(task.id)
        return pending or task

    async def get(self, task_id: uuid.UUID) -> Task:
        task = await self.repository.get(task_id)
        if task is None:
            raise TaskNotFoundError
        return task

    async def list(
        self,
        *,
        status: TaskStatus | None,
        priority: TaskPriority | None,
        offset: int,
        limit: int,
    ) -> list[Task]:
        return await self.repository.list(
            status=status,
            priority=priority,
            offset=offset,
            limit=limit,
        )

    async def cancel(self, task_id: uuid.UUID) -> Task:
        task = await self.get(task_id)
        if task.status == TaskStatus.CANCELLED:
            return task
        if task.status in {TaskStatus.COMPLETED, TaskStatus.FAILED}:
            raise TaskCannotBeCancelledError

        cancelled = await self.repository.cancel(task_id)
        if cancelled is None:
            current = await self.get(task_id)
            if current.status == TaskStatus.CANCELLED:
                return current
            raise TaskCannotBeCancelledError
        return cancelled
