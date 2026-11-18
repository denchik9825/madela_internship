import hashlib

import pytest

USER_PAYLOAD = {
    "email": "ivan@example.com",
    "full_name": "Иван Петров",
    "password": "secret123",
    "phone": "+79990000000",
}


def test_create_user(client):
    response = client.post("/users", json=USER_PAYLOAD)

    assert response.status_code == 201
    data = response.json()
    assert data["id"] > 0
    assert data["email"] == USER_PAYLOAD["email"]
    assert data["full_name"] == USER_PAYLOAD["full_name"]
    assert data["phone"] == USER_PAYLOAD["phone"]
    assert data["created_at"]
    assert "password" not in data
    assert "password_hash" not in data


def test_password_is_hashed(client, db):
    client.post("/users", json=USER_PAYLOAD)

    expected = hashlib.sha256(USER_PAYLOAD["password"].encode()).hexdigest()

    assert db.password_hash(USER_PAYLOAD["email"]) == expected


def test_create_user_without_phone(client):
    payload = {**USER_PAYLOAD, "phone": None}

    response = client.post("/users", json=payload)

    assert response.status_code == 201
    assert response.json()["phone"] is None


def test_duplicate_email(client):
    first = client.post("/users", json=USER_PAYLOAD)
    second = client.post("/users", json=USER_PAYLOAD)

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json()["detail"] == (
        "пользователь с таким email уже существует"
    )


def test_get_user(client, user):
    response = client.get(f"/users/{user['id']}")

    assert response.status_code == 200
    assert response.json()["email"] == user["email"]


def test_get_user_not_found(client):
    response = client.get("/users/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "пользователь 999 не найден"


@pytest.mark.parametrize(
    "payload",
    [
        {**USER_PAYLOAD, "email": "bad"},
        {**USER_PAYLOAD, "password": "123"},
        {**USER_PAYLOAD, "full_name": ""},
        {"email": "ivan@example.com"},
    ],
)
def test_create_user_validation(client, payload):
    response = client.post("/users", json=payload)

    assert response.status_code == 422
