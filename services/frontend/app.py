import os
import time
import requests
from flask import Flask, jsonify, redirect, render_template_string, request, url_for
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)

REQUEST_COUNT = Counter(
    "frontend_requests_total",
    "Total HTTP requests to frontend",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "frontend_request_duration_seconds",
    "HTTP request latency in seconds for frontend",
    ["endpoint"],
)

TASK_SERVICE_URL = os.environ.get("TASK_SERVICE_URL", "http://task-service:5001")
ANALYTICS_SERVICE_URL = os.environ.get("ANALYTICS_SERVICE_URL", "http://analytics-service:5002")
APP_VERSION = os.environ.get("APP_VERSION", "v1.0")

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>TaskHub - Microservices Task Manager</title>
  <style>
    body { font-family: Arial, sans-serif; background: #f4f6f8; color: #1f2937; margin: 0; padding: 0; }
    header { background: #1e3a8a; color: #ffffff; padding: 16px 32px; display: flex; justify-content: space-between; align-items: center; }
    header h1 { margin: 0; font-size: 22px; }
    .version-badge { background: #2563eb; padding: 4px 10px; border-radius: 4px; font-size: 13px; font-weight: bold; }
    main { max-width: 980px; margin: 24px auto; padding: 0 16px; }
    .cards { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 22px; }
    .card { background: #ffffff; border: 1px solid #d1d5db; border-radius: 6px; padding: 14px; text-align: center; }
    .card .label { font-size: 12px; color: #4b5563; text-transform: uppercase; }
    .card .value { font-size: 24px; font-weight: bold; margin-top: 6px; color: #111827; }
    .panel { background: #ffffff; border: 1px solid #d1d5db; border-radius: 6px; padding: 18px; margin-bottom: 20px; }
    .panel h2 { margin-top: 0; font-size: 17px; border-bottom: 1px solid #e5e7eb; padding-bottom: 8px; }
    form.add-form { display: flex; gap: 10px; flex-wrap: wrap; }
    input[type="text"], select { padding: 8px 10px; border: 1px solid #9ca3af; border-radius: 4px; font-size: 14px; }
    input[name="title"] { flex: 2; min-width: 200px; }
    input[name="description"] { flex: 2; min-width: 200px; }
    button { background: #1e40af; color: #ffffff; border: none; padding: 8px 14px; border-radius: 4px; cursor: pointer; font-size: 13px; }
    button.btn-done { background: #047857; }
    button.btn-del { background: #b91c1c; }
    table { width: 100%; border-collapse: collapse; margin-top: 10px; }
    th, td { border: 1px solid #d1d5db; padding: 9px 10px; text-align: left; font-size: 14px; }
    th { background: #f3f4f6; }
    .status-completed { color: #047857; font-weight: bold; }
    .status-pending { color: #b45309; font-weight: bold; }
    .error-banner { background: #fee2e2; color: #991b1b; padding: 10px 14px; border-radius: 4px; margin-bottom: 16px; }
  </style>
</head>
<body>
  <header>
    <h1>TaskHub Cloud Microservices</h1>
    <span class="version-badge" id="app-version">{{ version }}</span>
  </header>
  <main>
    {% if error %}
      <div class="error-banner">{{ error }}</div>
    {% endif %}

    <section class="cards">
      <div class="card">
        <div class="label">Total Tasks</div>
        <div class="value" id="stat-total">{{ analytics.total_tasks }}</div>
      </div>
      <div class="card">
        <div class="label">Completed</div>
        <div class="value" id="stat-completed">{{ analytics.completed_tasks }}</div>
      </div>
      <div class="card">
        <div class="label">Pending</div>
        <div class="value" id="stat-pending">{{ analytics.pending_tasks }}</div>
      </div>
      <div class="card">
        <div class="label">Completion Rate</div>
        <div class="value" id="stat-rate">{{ analytics.completion_rate_pct }}%</div>
      </div>
    </section>

    <section class="panel">
      <h2>Create New Task</h2>
      <form class="add-form" method="POST" action="/tasks">
        <input type="text" name="title" placeholder="Task title" required>
        <input type="text" name="description" placeholder="Short description">
        <select name="priority">
          <option value="high">High</option>
          <option value="medium" selected>Medium</option>
          <option value="low">Low</option>
        </select>
        <button type="submit" id="add-task-btn">Add Task</button>
      </form>
    </section>

    <section class="panel">
      <h2>Task List</h2>
      <table id="tasks-table">
        <thead>
          <tr>
            <th>ID</th>
            <th>Title</th>
            <th>Description</th>
            <th>Priority</th>
            <th>Status</th>
            <th>Actions</th>
          </tr>
        </thead>
        <tbody>
          {% for task in tasks %}
          <tr data-task-id="{{ task.id }}">
            <td>{{ task.id }}</td>
            <td>{{ task.title }}</td>
            <td>{{ task.description }}</td>
            <td>{{ task.priority }}</td>
            <td class="status-{{ task.status }}">{{ task.status }}</td>
            <td>
              {% if task.status != 'completed' %}
              <form method="POST" action="/tasks/{{ task.id }}/complete" style="display:inline;">
                <button type="submit" class="btn-done">Complete</button>
              </form>
              {% endif %}
              <form method="POST" action="/tasks/{{ task.id }}/delete" style="display:inline;">
                <button type="submit" class="btn-del">Delete</button>
              </form>
            </td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </section>
  </main>
</body>
</html>
"""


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
    return jsonify({"status": "healthy", "service": "frontend", "version": APP_VERSION}), 200


@app.route("/version", methods=["GET"])
def version():
    return jsonify({"version": APP_VERSION}), 200


@app.route("/metrics", methods=["GET"])
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


@app.route("/", methods=["GET"])
def index():
    tasks = []
    analytics = {
        "total_tasks": 0,
        "completed_tasks": 0,
        "pending_tasks": 0,
        "completion_rate_pct": 0.0,
    }
    error = None
    try:
        t_resp = requests.get(f"{TASK_SERVICE_URL}/api/tasks", timeout=5)
        t_resp.raise_for_status()
        tasks = t_resp.json().get("tasks", [])
    except Exception as exc:
        error = f"Task service unavailable: {exc}"

    try:
        a_resp = requests.get(f"{ANALYTICS_SERVICE_URL}/api/analytics", timeout=5)
        if a_resp.status_code == 200:
            analytics = a_resp.json()
    except Exception:
        pass

    return render_template_string(
        HTML_TEMPLATE,
        tasks=tasks,
        analytics=analytics,
        version=APP_VERSION,
        error=error,
    )


@app.route("/tasks", methods=["POST"])
def add_task():
    title = (request.form.get("title") or "").strip()
    description = (request.form.get("description") or "").strip()
    priority = (request.form.get("priority") or "medium").lower()
    if title:
        requests.post(
            f"{TASK_SERVICE_URL}/api/tasks",
            json={"title": title, "description": description, "priority": priority},
            timeout=5,
        )
    return redirect(url_for("index"))


@app.route("/tasks/<int:task_id>/complete", methods=["POST"])
def complete_task(task_id):
    requests.put(
        f"{TASK_SERVICE_URL}/api/tasks/{task_id}",
        json={"status": "completed"},
        timeout=5,
    )
    return redirect(url_for("index"))


@app.route("/tasks/<int:task_id>/delete", methods=["POST"])
def remove_task(task_id):
    requests.delete(f"{TASK_SERVICE_URL}/api/tasks/{task_id}", timeout=5)
    return redirect(url_for("index"))


@app.route("/api/tasks", methods=["GET"])
def proxy_tasks():
    resp = requests.get(f"{TASK_SERVICE_URL}/api/tasks", timeout=5)
    return jsonify(resp.json()), resp.status_code


@app.route("/api/analytics", methods=["GET"])
def proxy_analytics():
    resp = requests.get(f"{ANALYTICS_SERVICE_URL}/api/analytics", timeout=5)
    return jsonify(resp.json()), resp.status_code


@app.route("/api/workload", methods=["GET"])
def proxy_workload():
    rounds = request.args.get("rounds", "12000")
    resp = requests.get(f"{TASK_SERVICE_URL}/api/workload", params={"rounds": rounds}, timeout=15)
    return jsonify(resp.json()), resp.status_code


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
