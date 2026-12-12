from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from api.database import get_session
from api.main import app


def test_health_endpoint() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_database_health_endpoint() -> None:
    session = AsyncMock()

    async def override_session():
        yield session

    app.dependency_overrides[get_session] = override_session
    try:
        with TestClient(app) as client:
            response = client.get("/health/db")
    finally:
        app.dependency_overrides.pop(get_session)

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}
    session.execute.assert_awaited_once()
