import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status as http_status

from app.api.deps import get_task_service
from app.models.task import TaskPriority, TaskStatus
from app.schemas.task import TaskCreate, TaskRead, TaskStatusRead
from app.services.task_service import (
    TaskCannotBeCancelledError,
    TaskNotFoundError,
    TaskQueueError,
    TaskService,
)

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.post("", response_model=TaskRead, status_code=http_status.HTTP_201_CREATED)
async def create_task(
    payload: TaskCreate,
    service: TaskService = Depends(get_task_service),
) -> TaskRead:
    try:
        return await service.create(payload)
    except TaskQueueError as exc:
        raise HTTPException(
            status_code=http_status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Task was created, but could not be queued",
        ) from exc


@router.get("", response_model=list[TaskRead])
async def list_tasks(
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
    service: TaskService = Depends(get_task_service),
) -> list[TaskRead]:
    return await service.list(
        status=status,
        priority=priority,
        offset=offset,
        limit=limit,
    )


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(
    task_id: uuid.UUID,
    service: TaskService = Depends(get_task_service),
) -> TaskRead:
    try:
        return await service.get(task_id)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Task not found") from exc


@router.delete("/{task_id}", response_model=TaskRead)
async def cancel_task(
    task_id: uuid.UUID,
    service: TaskService = Depends(get_task_service),
) -> TaskRead:
    try:
        return await service.cancel(task_id)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Task not found") from exc
    except TaskCannotBeCancelledError as exc:
        raise HTTPException(status_code=409, detail="Task can no longer be cancelled") from exc


@router.get("/{task_id}/status", response_model=TaskStatusRead)
async def get_task_status(
    task_id: uuid.UUID,
    service: TaskService = Depends(get_task_service),
) -> TaskStatusRead:
    try:
        task = await service.get(task_id)
    except TaskNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Task not found") from exc
    return TaskStatusRead(id=task.id, status=task.status)
