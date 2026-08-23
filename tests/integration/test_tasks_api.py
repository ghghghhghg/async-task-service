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
