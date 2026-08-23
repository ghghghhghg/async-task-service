import json
import uuid

import aio_pika
from aio_pika import DeliveryMode, Message

from app.core.config import settings
from app.models.task import TaskPriority

PRIORITY_TO_RABBIT = {
    TaskPriority.LOW: 1,
    TaskPriority.MEDIUM: 5,
    TaskPriority.HIGH: 10,
}


class RabbitMQClient:
    def __init__(self, url: str, queue_name: str):
        self.url = url
        self.queue_name = queue_name
        self.connection: aio_pika.RobustConnection | None = None
        self.channel: aio_pika.abc.AbstractChannel | None = None
        self.queue: aio_pika.abc.AbstractQueue | None = None

    async def connect(self, *, prefetch_count: int | None = None) -> None:
        self.connection = await aio_pika.connect_robust(self.url)
        self.channel = await self.connection.channel(publisher_confirms=True)
        if prefetch_count is not None:
            await self.channel.set_qos(prefetch_count=prefetch_count)
        self.queue = await self.channel.declare_queue(
            self.queue_name,
            durable=True,
            arguments={"x-max-priority": 10},
        )

    async def publish_task(self, task_id: uuid.UUID, priority: TaskPriority) -> None:
        if self.channel is None:
            raise RuntimeError("RabbitMQ connection is not initialized")

        body = json.dumps({"task_id": str(task_id)}).encode("utf-8")
        message = Message(
            body=body,
            content_type="application/json",
            delivery_mode=DeliveryMode.PERSISTENT,
            priority=PRIORITY_TO_RABBIT[priority],
            message_id=str(task_id),
        )
        await self.channel.default_exchange.publish(
            message,
            routing_key=self.queue_name,
            mandatory=True,
        )

    async def close(self) -> None:
        if self.connection is not None and not self.connection.is_closed:
            await self.connection.close()


def build_rabbitmq_client() -> RabbitMQClient:
    return RabbitMQClient(settings.rabbitmq_url, settings.rabbitmq_queue)
