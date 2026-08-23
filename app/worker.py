import asyncio
import json
import logging
import uuid

from aio_pika.abc import AbstractIncomingMessage

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.messaging.rabbitmq import build_rabbitmq_client
from app.services.task_processor import TaskProcessor

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def handle_message(
    message: AbstractIncomingMessage,
    processor: TaskProcessor,
    semaphore: asyncio.Semaphore,
) -> None:
    try:
        try:
            payload = json.loads(message.body.decode("utf-8"))
            task_id = uuid.UUID(payload["task_id"])
        except (json.JSONDecodeError, KeyError, ValueError):
            logger.exception("Invalid message, rejecting without requeue")
            await message.reject(requeue=False)
            return

        async with message.process(requeue=True):
            await processor.process(task_id)
    finally:
        semaphore.release()


async def main() -> None:
    rabbitmq = build_rabbitmq_client()
    await rabbitmq.connect(prefetch_count=settings.worker_concurrency)
    if rabbitmq.queue is None:
        raise RuntimeError("RabbitMQ queue was not initialized")

    processor = TaskProcessor(AsyncSessionLocal)
    semaphore = asyncio.Semaphore(settings.worker_concurrency)
    running: set[asyncio.Task] = set()

    logger.info("Worker started with concurrency=%s", settings.worker_concurrency)

    try:
        async with rabbitmq.queue.iterator() as queue_iter:
            async for message in queue_iter:
                await semaphore.acquire()
                job = asyncio.create_task(handle_message(message, processor, semaphore))
                running.add(job)
                job.add_done_callback(running.discard)
    finally:
        if running:
            await asyncio.gather(*running, return_exceptions=True)
        await rabbitmq.close()


if __name__ == "__main__":
    asyncio.run(main())
