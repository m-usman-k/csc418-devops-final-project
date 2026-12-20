import os
import time
import requests
from flask import Flask, jsonify, request
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)

REQUEST_COUNT = Counter(
    "analytics_service_requests_total",
    "Total HTTP requests to analytics-service",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "analytics_service_request_duration_seconds",
    "HTTP request latency in seconds for analytics-service",
    ["endpoint"],
)

TASK_SERVICE_URL = os.environ.get("TASK_SERVICE_URL", "http://task-service:5001")


@app.before_request
def start_timer():
    request._start_time = time.time()


@app.after_request
def record_metrics(response):
    endpoint = request.endpoint or "unknown"
    if endpoint != "metrics":
        REQUEST_COUNT.labels(request.method, endpoint, str(response.status_code)).inc()
        if hasattr(request, "_start_time"):
            REQUEST_LATENCY.labels(endpoint).observe(time.time() - request._start_time)
    return response


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy", "service": "analytics-service"}), 200


@app.route("/metrics", methods=["GET"])
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


@app.route("/api/analytics", methods=["GET"])
def get_analytics():
    try:
        resp = requests.get(f"{TASK_SERVICE_URL}/api/tasks", timeout=5)
        resp.raise_for_status()
        tasks = resp.json().get("tasks", [])
    except Exception as exc:
        return jsonify({"error": f"Failed to reach task-service: {exc}"}), 502

    total = len(tasks)
    completed = sum(1 for t in tasks if t.get("status") == "completed")
    pending = total - completed
    completion_rate = round((completed / total) * 100, 1) if total > 0 else 0.0

    by_priority = {"high": 0, "medium": 0, "low": 0}
    for t in tasks:
        prio = (t.get("priority") or "medium").lower()
        if prio in by_priority:
            by_priority[prio] += 1

    return jsonify({
        "total_tasks": total,
        "completed_tasks": completed,
        "pending_tasks": pending,
        "completion_rate_pct": completion_rate,
        "by_priority": by_priority,
    }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002)
