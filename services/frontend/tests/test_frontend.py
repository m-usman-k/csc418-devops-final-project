from unittest.mock import MagicMock, patch
import app as frontend_app


def test_health():
    client = frontend_app.app.test_client()
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["service"] == "frontend"


def test_index_renders_tasks_and_analytics():
    tasks_resp = MagicMock()
    tasks_resp.json.return_value = {
        "tasks": [{"id": 1, "title": "Sample Task", "description": "Demo", "priority": "high", "status": "pending"}]
    }
    tasks_resp.raise_for_status.return_value = None

    analytics_resp = MagicMock()
    analytics_resp.status_code = 200
    analytics_resp.json.return_value = {
        "total_tasks": 1,
        "completed_tasks": 0,
        "pending_tasks": 1,
        "completion_rate_pct": 0.0,
    }

    with patch.object(frontend_app.requests, "get", side_effect=[tasks_resp, analytics_resp]):
        client = frontend_app.app.test_client()
        resp = client.get("/")
        assert resp.status_code == 200
        assert b"TaskHub Cloud Microservices" in resp.data
        assert b"Sample Task" in resp.data


def test_metrics_endpoint():
    client = frontend_app.app.test_client()
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert b"frontend_requests_total" in resp.data
