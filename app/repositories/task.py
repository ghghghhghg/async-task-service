import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Task, TaskPriority, TaskStatus
from app.schemas.task import TaskCreate


class TaskRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(self, data: TaskCreate) -> Task:
        task = Task(
            title=data.title,
            description=data.description,
            priority=data.priority,
            status=TaskStatus.NEW,
        )
        self.session.add(task)
        await self.session.commit()
        await self.session.refresh(task)
        return task

    async def get(self, task_id: uuid.UUID) -> Task | None:
        return await self.session.get(Task, task_id)

    async def list(
        self,
        *,
        status: TaskStatus | None,
        priority: TaskPriority | None,
        offset: int,
        limit: int,
    ) -> list[Task]:
        stmt = select(Task)
        if status is not None:
            stmt = stmt.where(Task.status == status)
        if priority is not None:
            stmt = stmt.where(Task.priority == priority)
        stmt = stmt.order_by(Task.created_at.desc()).offset(offset).limit(limit)
        result = await self.session.scalars(stmt)
        return list(result.all())

    async def set_pending(self, task_id: uuid.UUID) -> Task | None:
        return await self._set_values(task_id, status=TaskStatus.PENDING)

    async def set_in_progress(self, task_id: uuid.UUID) -> Task | None:
        return await self._set_values(
            task_id,
            status=TaskStatus.IN_PROGRESS,
            started_at=datetime.now(timezone.utc),
            error=None,
        )

    async def set_completed(self, task_id: uuid.UUID, result: str) -> Task | None:
        return await self._set_values(
            task_id,
            status=TaskStatus.COMPLETED,
            finished_at=datetime.now(timezone.utc),
            result=result,
            error=None,
        )

    async def set_failed(self, task_id: uuid.UUID, error: str) -> Task | None:
        return await self._set_values(
            task_id,
            status=TaskStatus.FAILED,
            finished_at=datetime.now(timezone.utc),
            error=error,
        )

    async def cancel(self, task_id: uuid.UUID) -> Task | None:
        stmt = (
            update(Task)
            .where(
                Task.id == task_id,
                Task.status.notin_([TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED]),
            )
            .values(
                status=TaskStatus.CANCELLED,
                finished_at=datetime.now(timezone.utc),
            )
            .returning(Task)
        )
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()
        await self.session.commit()
        return task

    async def _set_values(self, task_id: uuid.UUID, **values) -> Task | None:
        stmt = update(Task).where(Task.id == task_id).values(**values).returning(Task)
        result = await self.session.execute(stmt)
        task = result.scalar_one_or_none()
        await self.session.commit()
        return task
