from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.messaging.rabbitmq import RabbitMQClient
from app.repositories.task import TaskRepository
from app.services.task_service import TaskService


def get_publisher(request: Request) -> RabbitMQClient:
    return request.app.state.rabbitmq


def get_task_service(
    session: AsyncSession = Depends(get_session),
    publisher: RabbitMQClient = Depends(get_publisher),
) -> TaskService:
    return TaskService(TaskRepository(session), publisher)
