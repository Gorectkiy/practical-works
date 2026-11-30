import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.main import app, items_db

samples = json.loads(Path(__file__).with_name("items.json").read_text())


@pytest.fixture
def client():
    items_db.clear()
    with TestClient(app) as session:
        yield session
    items_db.clear()


@pytest.fixture
def laptop(client):
    item = samples[0]
    assert client.post("/items/", json=item).status_code == 201
    return item


def test_root(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Hello, QA!"}


@pytest.mark.parametrize("item", samples, ids=[item["name"] for item in samples])
def test_create_item(client, item):
    response = client.post("/items/", json=item)
    assert response.status_code == 201
    assert response.json() == {"message": f"Item {item['name']} created"}


def test_create_duplicate_item(client, laptop):
    response = client.post("/items/", json=laptop)
    assert response.status_code == 400
    assert response.json()["detail"] == "Item already exists"


def test_get_item(client, laptop):
    response = client.get("/items/Laptop")
    assert response.status_code == 200
    assert response.json() == laptop


def test_get_non_existent_item(client):
    response = client.get("/items/Nonexistent")
    assert response.status_code == 404
    assert response.json()["detail"] == "Item not found"


def test_get_all_items(client, laptop):
    response = client.get("/items/")
    assert response.status_code == 200
    assert response.json() == [laptop]


def test_delete_item(client, laptop):
    response = client.delete("/items/Laptop")
    assert response.status_code == 200
    assert response.json() == {"message": "Item Laptop deleted"}
    assert client.get("/items/Laptop").status_code == 404


def test_delete_missing_item(client):
    response = client.delete("/items/Nonexistent")
    assert response.status_code == 404
    assert response.json()["detail"] == "Item not found"
