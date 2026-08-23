import uuid

from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.api.deps import get_publisher
from app.db.base import Base
from app.db.session import get_session
from app.main import app

from app.models.task import Task, TaskStatus


class FakePublisher:
    def __init__(self):
        self.messages = []

    async def publish_task(self, task_id, priority):
        self.messages.append((task_id, priority))


@pytest_asyncio.fixture
async def session_factory():
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    yield factory
    await engine.dispose()


@pytest_asyncio.fixture
async def client(session_factory) -> AsyncGenerator[AsyncClient, None]:
    publisher = FakePublisher()

    async def override_session():
        async with session_factory() as session:
            yield session

    def override_publisher():
        return publisher

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[get_publisher] = override_publisher

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_task_lifecycle_api(client: AsyncClient):
    create_response = await client.post(
        "/api/v1/tasks",
        json={"title": "report", "description": "make report", "priority": "HIGH"},
    )
    assert create_response.status_code == 201
    task = create_response.json()
    assert task["status"] == "PENDING"

    task_id = task["id"]

    get_response = await client.get(f"/api/v1/tasks/{task_id}")
    assert get_response.status_code == 200
    assert get_response.json()["id"] == task_id

    status_response = await client.get(f"/api/v1/tasks/{task_id}/status")
    assert status_response.status_code == 200
    assert status_response.json()["status"] == "PENDING"

    list_response = await client.get("/api/v1/tasks?priority=HIGH&limit=10&offset=0")
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1

    delete_response = await client.delete(f"/api/v1/tasks/{task_id}")
    assert delete_response.status_code == 200
    assert delete_response.json()["status"] == "CANCELLED"


@pytest.mark.asyncio
async def test_get_missing_task_returns_404(client: AsyncClient):
    missing_id = "00000000-0000-0000-0000-000000000000"

    response = await client.get(f"/api/v1/tasks/{missing_id}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Task not found"}


@pytest.mark.asyncio
async def test_task_list_filter_and_pagination(client: AsyncClient):
    tasks = [
        {"title": "low task", "description": "first", "priority": "LOW"},
        {"title": "high task 1", "description": "second", "priority": "HIGH"},
        {"title": "high task 2", "description": "third", "priority": "HIGH"},
    ]

    for task in tasks:
        response = await client.post("/api/v1/tasks", json=task)
        assert response.status_code == 201

    response = await client.get(
        "/api/v1/tasks?priority=HIGH&offset=0&limit=1"
    )

    assert response.status_code == 200

    result = response.json()

    assert len(result) == 1
    assert result[0]["priority"] == "HIGH"


@pytest.mark.asyncio
async def test_completed_task_cannot_be_cancelled(
    client: AsyncClient,
    session_factory,
):
    create_response = await client.post(
        "/api/v1/tasks",
        json={
            "title": "completed task",
            "description": "cannot be cancelled",
            "priority": "MEDIUM",
        },
    )

    assert create_response.status_code == 201

    task_id = uuid.UUID(create_response.json()["id"])

    async with session_factory() as session:
        task = await session.get(Task, task_id)
        task.status = TaskStatus.COMPLETED
        await session.commit()

    delete_response = await client.delete(f"/api/v1/tasks/{task_id}")

    assert delete_response.status_code == 409
    assert delete_response.json() == {
        "detail": "Task can no longer be cancelled"
    }
