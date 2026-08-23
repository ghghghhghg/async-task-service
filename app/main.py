from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1.tasks import router as tasks_router
from app.core.config import settings
from app.messaging.rabbitmq import build_rabbitmq_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    rabbitmq = build_rabbitmq_client()
    await rabbitmq.connect()
    app.state.rabbitmq = rabbitmq
    yield
    await rabbitmq.close()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    lifespan=lifespan,
)
app.include_router(tasks_router, prefix="/api/v1")


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok"}
