from decimal import Decimal

import pytest


def create_order(client, user_id, items):
    return client.post(
        "/orders",
        json={"user_id": user_id, "items": items},
    )


def test_create_order(client, user, product_factory):
    keyboard = product_factory(
        title="Клавиатура", price="4500.00", stock=10
    )
    mouse = product_factory(title="Мышь", price="1500.00", stock=25)

    response = create_order(
        client,
        user["id"],
        [
            {"product_id": keyboard["id"], "quantity": 1},
            {"product_id": mouse["id"], "quantity": 2},
        ],
    )

    assert response.status_code == 201
    data = response.json()
    assert data["id"] > 0
    assert data["user_id"] == user["id"]
    assert data["status"] == "new"
    assert Decimal(data["total"]) == Decimal("7500.00")

    items = {item["product_id"]: item for item in data["items"]}
    assert items[keyboard["id"]]["product_title"] == "Клавиатура"
    assert items[keyboard["id"]]["quantity"] == 1
    assert Decimal(items[keyboard["id"]]["unit_price"]) == Decimal("4500.00")
    assert items[mouse["id"]]["quantity"] == 2


def test_create_order_decreases_stock(client, user, product_factory):
    keyboard = product_factory(stock=10)
    mouse = product_factory(title="Мышь", price="1500.00", stock=25)

    create_order(
        client,
        user["id"],
        [
            {"product_id": keyboard["id"], "quantity": 3},
            {"product_id": mouse["id"], "quantity": 5},
        ],
    )

    assert client.get(f"/products/{keyboard['id']}").json()["stock"] == 7
    assert client.get(f"/products/{mouse['id']}").json()["stock"] == 20


def test_order_rejects_duplicate_products(client, user, product_factory):
    product = product_factory()

    response = create_order(
        client,
        user["id"],
        [
            {"product_id": product["id"], "quantity": 1},
            {"product_id": product["id"], "quantity": 2},
        ],
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "один товар указан в заказе несколько раз"
    )


def test_order_unknown_user(client, product_factory):
    product = product_factory()

    response = create_order(
        client,
        999,
        [{"product_id": product["id"], "quantity": 1}],
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "пользователь 999 не найден"


def test_order_unknown_product(client, user):
    response = create_order(
        client,
        user["id"],
        [{"product_id": 999, "quantity": 1}],
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "товар 999 не найден"


def test_order_inactive_product(client, user, product_factory, db):
    product = product_factory(title="Клавиатура")
    db.deactivate_product(product["id"])

    response = create_order(
        client,
        user["id"],
        [{"product_id": product["id"], "quantity": 1}],
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "товар «Клавиатура» недоступен"


def test_order_not_enough_stock(client, user, product_factory):
    product = product_factory(title="Клавиатура", stock=1)

    response = create_order(
        client,
        user["id"],
        [{"product_id": product["id"], "quantity": 2}],
    )

    assert response.status_code == 409
    assert response.json()["detail"] == (
        "товара «Клавиатура» осталось только 1 шт."
    )
    assert client.get(f"/products/{product['id']}").json()["stock"] == 1


def test_order_rolls_back_on_error(client, user, product_factory):
    keyboard = product_factory(title="Клавиатура", stock=10)
    mouse = product_factory(title="Мышь", price="1500.00", stock=1)

    response = create_order(
        client,
        user["id"],
        [
            {"product_id": keyboard["id"], "quantity": 2},
            {"product_id": mouse["id"], "quantity": 5},
        ],
    )

    assert response.status_code == 409
    assert client.get(f"/products/{keyboard['id']}").json()["stock"] == 10
    assert client.get(f"/products/{mouse['id']}").json()["stock"] == 1


def test_order_invalidates_products_cache(
    client, user, product_factory, fake_redis
):
    product = product_factory()
    client.get("/products")
    assert "products:0:10" in fake_redis.storage

    create_order(
        client,
        user["id"],
        [{"product_id": product["id"], "quantity": 1}],
    )

    assert "products:0:10" not in fake_redis.storage


def test_get_order(client, user, product_factory):
    product = product_factory()
    created = create_order(
        client,
        user["id"],
        [{"product_id": product["id"], "quantity": 2}],
    ).json()

    response = client.get(f"/orders/{created['id']}")

    assert response.status_code == 200
    assert response.json()["id"] == created["id"]
    assert len(response.json()["items"]) == 1


def test_get_order_not_found(client):
    response = client.get("/orders/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "заказ 999 не найден"


def test_user_orders(client, user, product_factory):
    product = product_factory()
    first = create_order(
        client,
        user["id"],
        [{"product_id": product["id"], "quantity": 1}],
    ).json()
    second = create_order(
        client,
        user["id"],
        [{"product_id": product["id"], "quantity": 2}],
    ).json()

    response = client.get(f"/users/{user['id']}/orders")

    assert response.status_code == 200
    assert {order["id"] for order in response.json()} == {
        first["id"],
        second["id"],
    }


def test_user_orders_unknown_user(client):
    response = client.get("/users/999/orders")

    assert response.status_code == 404
    assert response.json()["detail"] == "пользователь 999 не найден"


@pytest.mark.parametrize(
    "payload",
    [
        {"items": [{"product_id": 1, "quantity": 1}]},
        {"user_id": 1, "items": []},
        {"user_id": 1, "items": [{"product_id": 1, "quantity": 0}]},
        {"user_id": 1, "items": [{"quantity": 1}]},
    ],
)
def test_create_order_validation(client, payload):
    response = client.post("/orders", json=payload)

    assert response.status_code == 422
