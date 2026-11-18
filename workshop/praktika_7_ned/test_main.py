from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_root():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"service": "praktika-7", "status": "ok"}


def test_unknown_path():
    response = client.get("/unknown")

    assert response.status_code == 404
