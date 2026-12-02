from fastapi.testclient import TestClient

from lab_api.main import app


def test_health() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_unknown_route() -> None:
    with TestClient(app) as client:
        response = client.get("/missing")

    assert response.status_code == 404
