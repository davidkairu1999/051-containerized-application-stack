from unittest.mock import MagicMock

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.store import Store


@pytest.fixture
def store():
    return MagicMock()


@pytest.fixture
def client(store):
    with TestClient(create_app(store)) as client:
        yield client


def test_health_and_ready(client, store):
    assert client.get("/health").json() == {"status": "alive"}
    assert client.get("/ready").json() == {"status": "ready", "storage": "postgresql"}
    store.initialize.assert_called_once()
    store.ready.assert_called_once()


def test_html_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Your tasks. Persisted." in response.text


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": ""},
        {"title": "  "},
        {"title": "a" * 121},
        {"title": 1},
        {"title": "a", "extra": 1},
    ],
)
def test_invalid_create(client, store, payload):
    assert client.post("/api/tasks", json=payload).status_code == 422
    store.create.assert_not_called()


def test_create_trims_title(client, store):
    store.create.return_value = {"id": 1, "title": "test", "done": False}
    response = client.post("/api/tasks", json={"title": " test "})
    assert response.status_code == 201 and response.json()["id"] == 1
    store.create.assert_called_once_with("test")


def test_list(client, store):
    store.list.return_value = [{"id": 3, "title": "test", "done": True}]
    assert client.get("/api/tasks").json() == store.list.return_value


def test_update(client, store):
    store.update.return_value = {"id": 3, "title": "changed", "done": True}
    response = client.put("/api/tasks/3", json={"title": "changed", "done": True})
    assert response.status_code == 200 and response.json()["done"] is True
    store.update.assert_called_once_with(3, "changed", True)


@pytest.mark.parametrize("done", ["true", 1, None])
def test_strict_boolean(client, done):
    assert client.put("/api/tasks/3", json={"title": "x", "done": done}).status_code == 422


def test_missing_update(client, store):
    store.update.return_value = None
    assert client.put("/api/tasks/5", json={"title": "x", "done": True}).status_code == 404


def test_delete(client, store):
    store.delete.return_value = {"id": 3}
    response = client.delete("/api/tasks/3")
    assert response.status_code == 204 and response.content == b""
    store.delete.return_value = None
    assert client.delete("/api/tasks/3").status_code == 404


@pytest.mark.parametrize("task_id", ["0", "-1", "oops", "2147483648"])
def test_invalid_id(client, store, task_id):
    assert client.delete("/api/tasks/" + task_id).status_code == 422
    store.delete.assert_not_called()


def test_database_failure_does_not_leak_details(client, store):
    store.ready.side_effect = psycopg.OperationalError("sensitive internal error")
    response = client.get("/ready")
    assert response.status_code == 503
    assert response.json() == {"detail": "database temporarily unavailable"}


def test_bounded_startup_failure(store):
    store.initialize.side_effect = psycopg.OperationalError("unavailable")
    with pytest.raises(RuntimeError, match="bounded startup"), TestClient(create_app(store, 3, 0)):
        pass
    assert store.initialize.call_count == 3


def test_startup_retries(store):
    store.initialize.side_effect = [psycopg.OperationalError("wait"), None]
    with TestClient(create_app(store, 3, 0)) as client:
        assert client.get("/health").status_code == 200
    assert store.initialize.call_count == 2


def test_sql_is_parameterized(monkeypatch):
    connection = MagicMock()
    context = MagicMock()
    context.__enter__.return_value = connection
    store = Store()
    monkeypatch.setattr(store, "connect", lambda: context)
    hostile = "'); DROP TABLE tasks;--"
    store.create(hostile)
    query, values = connection.execute.call_args.args
    assert hostile not in query and values == (hostile,) and "%s" in query
    store.update(4, hostile, True)
    query, values = connection.execute.call_args.args
    assert hostile not in query and values == (hostile, True, 4)
    store.delete(4)
    assert connection.execute.call_args.args == ("DELETE FROM tasks WHERE id=%s RETURNING id", (4,))


def test_store_initialization_and_reads(monkeypatch):
    connection = MagicMock()
    context = MagicMock()
    context.__enter__.return_value = connection
    store = Store()
    monkeypatch.setattr(store, "connect", lambda: context)
    store.initialize()
    assert "CREATE TABLE IF NOT EXISTS" in connection.execute.call_args.args[0]
    store.ready()
    assert connection.execute.call_args.args == ("SELECT 1 FROM tasks LIMIT 1",)
    store.list()
    assert "LIMIT 100" in connection.execute.call_args.args[0]
