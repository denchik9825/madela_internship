import json

import pytest


def test_create_product(client):
    response = client.post(
        "/products",
        json={
            "title": "Клавиатура",
            "description": "механика",
            "price": "4500.00",
            "stock": 10,
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["id"] > 0
    assert data["title"] == "Клавиатура"
    assert data["stock"] == 10
    assert data["is_active"] is True


def test_create_product_with_defaults(client):
    response = client.post(
        "/products",
        json={"title": "Мышь", "price": "1500.00"},
    )

    assert response.status_code == 201
    assert response.json()["stock"] == 0
    assert response.json()["description"] is None


def test_get_product(client, product):
    response = client.get(f"/products/{product['id']}")

    assert response.status_code == 200
    assert response.json()["title"] == product["title"]


def test_get_product_not_found(client):
    response = client.get("/products/999")

    assert response.status_code == 404
    assert response.json()["detail"] == "товар 999 не найден"


def test_list_products(client, product_factory):
    product_factory(title="Клавиатура")
    product_factory(title="Мышь")
    product_factory(title="Монитор")

    response = client.get("/products")

    assert response.status_code == 200
    assert [item["title"] for item in response.json()] == [
        "Клавиатура",
        "Мышь",
        "Монитор",
    ]


def test_list_products_pagination(client, product_factory):
    product_factory(title="Клавиатура")
    product_factory(title="Мышь")
    product_factory(title="Монитор")

    response = client.get("/products?limit=2&offset=1")

    assert response.status_code == 200
    assert [item["title"] for item in response.json()] == [
        "Мышь",
        "Монитор",
    ]


def test_list_products_out_of_range(client, product_factory):
    product_factory()

    response = client.get("/products?offset=10")

    assert response.status_code == 200
    assert response.json() == []


def test_list_products_caches_result(client, product_factory, fake_redis):
    product_factory(title="Клавиатура")

    response = client.get("/products")

    assert response.status_code == 200
    assert "products:0:10" in fake_redis.storage


def test_list_products_returns_cached_value(
    client, product_factory, fake_redis
):
    product_factory(title="Клавиатура")
    first = client.get("/products").json()
    cached = [{**first[0], "title": "Из кеша"}]
    fake_redis.storage["products:0:10"] = json.dumps(
        cached, ensure_ascii=False
    )

    second = client.get("/products").json()

    assert second[0]["title"] == "Из кеша"


def test_create_product_invalidates_cache(
    client, product_factory, fake_redis
):
    product_factory(title="Клавиатура")
    client.get("/products")
    assert "products:0:10" in fake_redis.storage

    product_factory(title="Мышь")

    assert "products:0:10" not in fake_redis.storage
    assert len(client.get("/products").json()) == 2


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "Клавиатура", "price": "0"},
        {"title": "Клавиатура", "price": "4500.00", "stock": -1},
        {"title": "", "price": "4500.00"},
        {"price": "4500.00"},
    ],
)
def test_create_product_validation(client, payload):
    response = client.post("/products", json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize("params", ["limit=0", "limit=101", "offset=-1"])
def test_list_products_validation(client, params):
    response = client.get(f"/products?{params}")

    assert response.status_code == 422
