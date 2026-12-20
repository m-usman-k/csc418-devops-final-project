from unittest.mock import MagicMock, patch
import app as analytics_app


def test_health():
    client = analytics_app.app.test_client()
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["service"] == "analytics-service"


def test_analytics_computation():
    fake_tasks = [
        {"id": 1, "title": "A", "priority": "high", "status": "completed"},
        {"id": 2, "title": "B", "priority": "medium", "status": "pending"},
        {"id": 3, "title": "C", "priority": "high", "status": "pending"},
    ]
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"tasks": fake_tasks}
    mock_resp.raise_for_status.return_value = None

    with patch.object(analytics_app.requests, "get", return_value=mock_resp):
        client = analytics_app.app.test_client()
        resp = client.get("/api/analytics")
        assert resp.status_code == 200
        data = resp.get_json()
        assert data["total_tasks"] == 3
        assert data["completed_tasks"] == 1
        assert data["pending_tasks"] == 2
        assert data["completion_rate_pct"] == 33.3
        assert data["by_priority"]["high"] == 2


def test_analytics_empty():
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"tasks": []}
    mock_resp.raise_for_status.return_value = None

    with patch.object(analytics_app.requests, "get", return_value=mock_resp):
        client = analytics_app.app.test_client()
        resp = client.get("/api/analytics")
        assert resp.status_code == 200
        assert resp.get_json()["completion_rate_pct"] == 0.0


def test_metrics_endpoint():
    client = analytics_app.app.test_client()
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert b"analytics_service_requests_total" in resp.data
