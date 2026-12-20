from unittest.mock import MagicMock, patch
import app as task_app


class FakeCursor:
    def __init__(self, rows=None, single=None):
        self._rows = rows or []
        self._single = single

    def execute(self, query, params=None):
        pass

    def fetchall(self):
        return self._rows

    def fetchone(self):
        return self._single

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


def make_fake_conn(rows=None, single=None):
    conn = MagicMock()
    conn.cursor.return_value = FakeCursor(rows=rows, single=single)
    return conn


def test_list_tasks():
    task_app._db_initialized = True
    sample = [{"id": 1, "title": "Build CI", "description": "Pipeline", "priority": "high", "status": "pending", "created_at": "2026-12-20 10:00:00"}]
    with patch.object(task_app, "get_db_connection", return_value=make_fake_conn(rows=sample)):
        client = task_app.app.test_client()
        resp = client.get("/api/tasks")
        assert resp.status_code == 200
        data = resp.get_json()
        assert len(data["tasks"]) == 1
        assert data["tasks"][0]["title"] == "Build CI"


def test_create_task_validation():
    task_app._db_initialized = True
    client = task_app.app.test_client()
    resp = client.post("/api/tasks", json={"title": "   "})
    assert resp.status_code == 400


def test_create_task_success():
    task_app._db_initialized = True
    created = {"id": 2, "title": "Run Tests", "description": "", "priority": "high", "status": "pending", "created_at": "2026-12-20 10:01:00"}
    with patch.object(task_app, "get_db_connection", return_value=make_fake_conn(single=created)):
        client = task_app.app.test_client()
        resp = client.post("/api/tasks", json={"title": "Run Tests", "priority": "high"})
        assert resp.status_code == 201
        assert resp.get_json()["task"]["id"] == 2


def test_update_task_not_found():
    task_app._db_initialized = True
    with patch.object(task_app, "get_db_connection", return_value=make_fake_conn(single=None)):
        client = task_app.app.test_client()
        resp = client.put("/api/tasks/999", json={"status": "completed"})
        assert resp.status_code == 404


def test_delete_task_success():
    task_app._db_initialized = True
    with patch.object(task_app, "get_db_connection", return_value=make_fake_conn(single={"id": 1})):
        client = task_app.app.test_client()
        resp = client.delete("/api/tasks/1")
        assert resp.status_code == 200
        assert resp.get_json()["deleted_id"] == 1


def test_metrics_endpoint():
    client = task_app.app.test_client()
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert b"task_service_requests_total" in resp.data
