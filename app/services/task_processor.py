import asyncio
import uuid

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.models.task import Task, TaskStatus
from app.repositories.task import TaskRepository


async def execute_task(task: Task) -> str:
    """Имитация полезной фоновой работы. Здесь подключается реальная бизнес-логика."""
    await asyncio.sleep(settings.task_processing_seconds)
    return f"Task '{task.title}' processed successfully"


class TaskProcessor:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]):
        self.session_factory = session_factory

    async def process(self, task_id: uuid.UUID) -> None:
        async with self.session_factory() as session:
            repository = TaskRepository(session)
            task = await repository.get(task_id)
            if task is None:
                return

            if task.status in {
                TaskStatus.CANCELLED,
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
            }:
                return

            task = await repository.set_in_progress(task_id)
            if task is None:
                return

        try:
            result = await execute_task(task)
        except Exception as exc:
            async with self.session_factory() as session:
                repository = TaskRepository(session)
                current = await repository.get(task_id)
                if current is not None and current.status != TaskStatus.CANCELLED:
                    await repository.set_failed(task_id, str(exc))
            return

        async with self.session_factory() as session:
            repository = TaskRepository(session)
            current = await repository.get(task_id)
            if current is None or current.status == TaskStatus.CANCELLED:
                return
            await repository.set_completed(task_id, result)
