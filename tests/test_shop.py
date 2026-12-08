import json
from io import BytesIO

import pytest
from PIL import Image


@pytest.fixture
def product():
    return {
        "name": "Leather wallet",
        "price": "39.90",
        "currency": "EUR",
        "description": "Black leather",
        "photo": "https://example.com/wallet.jpg",
        "stock": 3,
    }


@pytest.fixture
def account():
    return {
        "name": "Anna",
        "lastname": "Muller",
        "email": "anna@example.com",
        "password": "example-password",
    }


def register_and_sign_in(client, account):
    response = client.post("/users", json=account)
    assert response.status_code == 201, response.text
    user = response.json()

    response = client.post(
        "/token",
        data={"username": account["email"], "password": account["password"]},
    )
    assert response.status_code == 200, response.text
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    return user, headers


def test_catalog_create_update_and_delete(client, product):
    invalid = client.post("/items", json={**product, "stock": -1})
    assert invalid.status_code == 422
    assert client.get("/items").json() == []

    created = client.post("/items", json=product)
    assert created.status_code == 201, created.text
    item = created.json()
    assert item == {**product, "id": item["id"]}
    path = f"/items/{item['id']}"

    changes = {key: value for key, value in product.items() if key != "stock"}
    updated = client.put(path, json={**changes, "name": "Travel wallet"})
    assert updated.status_code == 200, updated.text
    assert client.get("/items").json() == [{**item, "name": "Travel wallet"}]

    assert client.delete(path).status_code == 204
    assert client.get("/items").json() == []


def test_login_and_profile(client, account):
    user, headers = register_and_sign_in(client, account)
    assert set(user) == {"id", "name", "lastname", "email"}
    assert client.get("/users/me", headers=headers).json() == user
    assert client.get("/users/me").status_code == 401

    wrong_password = client.post(
        "/token", data={"username": account["email"], "password": "wrong-password"}
    )
    assert wrong_password.status_code == 401


def test_cart_reserves_stock_and_checkout_preserves_the_deduction(client, product, account):
    user, headers = register_and_sign_in(client, account)
    created = client.post("/items", json=product)
    assert created.status_code == 201, created.text
    item_id = created.json()["id"]
    cart = f"/users/{user['id']}/cart"
    checkout = f"{cart}/checkout"
    cart_items = f"{cart}/items"
    purchase = {"item_id": item_id, "quantity": 2}

    assert client.post(cart_items, json=purchase).status_code == 401
    reservation = client.post(cart_items, json=purchase, headers=headers)
    assert reservation.status_code == 200, reservation.text
    assert reservation.json() == {**purchase, "remaining_stock": 1}
    assert client.post(cart_items, json=purchase, headers=headers).status_code == 409
    assert client.get(cart_items, headers=headers).json()[0]["quantity"] == 2

    order = client.post(checkout, headers=headers)
    assert order.status_code == 201, order.text
    assert order.json()["items"][0]["quantity"] == 2
    assert client.get(cart_items, headers=headers).json() == []
    assert client.get("/items").json()[0]["stock"] == 1
    assert client.post(checkout, headers=headers).status_code == 409


def test_product_photo_upload_and_retrieval(client, product):
    details = {key: value for key, value in product.items() if key != "photo"}
    form = {"details": json.dumps(details)}
    invalid = client.post(
        "/items/with-photo", data=form, files={"photo": ("fake.png", b"invalid", "image/png")}
    )
    assert invalid.status_code == 415
    assert client.get("/items").json() == []

    with BytesIO() as buffer:
        Image.new("RGB", (4, 4), "red").save(buffer, format="PNG")
        content = buffer.getvalue()
    uploaded = client.post(
        "/items/with-photo", data=form, files={"photo": ("wallet.png", content, "image/png")}
    )
    assert uploaded.status_code == 201, uploaded.text

    photo = client.get(uploaded.json()["photo"])
    assert photo.status_code == 200
    assert photo.headers["content-type"] == "image/png"
    assert photo.content == content
