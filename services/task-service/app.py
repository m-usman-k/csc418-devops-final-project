import hashlib
import os
import time
from flask import Flask, jsonify, request
import psycopg2
from psycopg2.extras import RealDictCursor
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)

REQUEST_COUNT = Counter(
    "task_service_requests_total",
    "Total HTTP requests to task-service",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "task_service_request_duration_seconds",
    "HTTP request latency in seconds for task-service",
    ["endpoint"],
)

DB_HOST = os.environ.get("DB_HOST", "postgres-service")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
DB_NAME = os.environ.get("DB_NAME", "taskhub")
DB_USER = os.environ.get("DB_USER", "taskhub_user")
DB_PASS = os.environ.get("DB_PASS", "taskhub_pass")

_db_initialized = False


def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
        cursor_factory=RealDictCursor,
        connect_timeout=5,
    )


def ensure_schema():
    global _db_initialized
    if _db_initialized:
        return
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id SERIAL PRIMARY KEY,
                    title VARCHAR(200) NOT NULL,
                    description TEXT DEFAULT '',
                    priority VARCHAR(20) DEFAULT 'medium',
                    status VARCHAR(20) DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            cur.execute("SELECT COUNT(*) AS cnt FROM tasks;")
            row = cur.fetchone()
            if row and row["cnt"] == 0:
                cur.execute(
                    """
                    INSERT INTO tasks (title, description, priority, status) VALUES
                    ('Configure Jenkins CI/CD Pipeline', 'Automate build, test, and deployment stages', 'high', 'completed'),
                    ('Deploy Minikube Cluster', 'Set up Kubernetes Deployments, Services, and HPA', 'high', 'pending'),
                    ('Integrate Prometheus and Grafana', 'Collect pod CPU, memory, and HTTP metrics', 'medium', 'pending');
                    """
                )
        conn.commit()
        _db_initialized = True
    finally:
        conn.close()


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
    try:
        ensure_schema()
        conn = get_db_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT 1;")
        conn.close()
        return jsonify({"status": "healthy", "service": "task-service", "database": "connected"}), 200
    except Exception as exc:
        return jsonify({"status": "unhealthy", "service": "task-service", "error": str(exc)}), 503


@app.route("/metrics", methods=["GET"])
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


@app.route("/api/tasks", methods=["GET"])
def list_tasks():
    ensure_schema()
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, title, description, priority, status, "
                "TO_CHAR(created_at, 'YYYY-MM-DD HH24:MI:SS') AS created_at "
                "FROM tasks ORDER BY id DESC;"
            )
            tasks = cur.fetchall()
        return jsonify({"tasks": [dict(t) for t in tasks]}), 200
    finally:
        conn.close()


@app.route("/api/tasks", methods=["POST"])
def create_task():
    ensure_schema()
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify({"error": "Task title is required"}), 400
    description = (data.get("description") or "").strip()
    priority = (data.get("priority") or "medium").lower()
    if priority not in ("low", "medium", "high"):
        priority = "medium"

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO tasks (title, description, priority, status) "
                "VALUES (%s, %s, %s, 'pending') "
                "RETURNING id, title, description, priority, status, "
                "TO_CHAR(created_at, 'YYYY-MM-DD HH24:MI:SS') AS created_at;",
                (title, description, priority),
            )
            task = dict(cur.fetchone())
        conn.commit()
        return jsonify({"task": task}), 201
    finally:
        conn.close()


@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
def update_task(task_id):
    ensure_schema()
    data = request.get_json(silent=True) or {}
    status = data.get("status")
    title = data.get("title")
    priority = data.get("priority")

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM tasks WHERE id = %s;", (task_id,))
            existing = cur.fetchone()
            if not existing:
                return jsonify({"error": "Task not found"}), 404

            new_title = title.strip() if isinstance(title, str) and title.strip() else existing["title"]
            new_status = status if status in ("pending", "completed") else existing["status"]
            new_priority = priority if priority in ("low", "medium", "high") else existing["priority"]

            cur.execute(
                "UPDATE tasks SET title = %s, status = %s, priority = %s WHERE id = %s "
                "RETURNING id, title, description, priority, status, "
                "TO_CHAR(created_at, 'YYYY-MM-DD HH24:MI:SS') AS created_at;",
                (new_title, new_status, new_priority, task_id),
            )
            updated = dict(cur.fetchone())
        conn.commit()
        return jsonify({"task": updated}), 200
    finally:
        conn.close()


@app.route("/api/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    ensure_schema()
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM tasks WHERE id = %s RETURNING id;", (task_id,))
            deleted = cur.fetchone()
            if not deleted:
                return jsonify({"error": "Task not found"}), 404
        conn.commit()
        return jsonify({"deleted_id": task_id}), 200
    finally:
        conn.close()


@app.route("/api/workload", methods=["GET"])
def workload():
    """Deterministic CPU + DB endpoint used during load testing to trigger HPA."""
    rounds = int(request.args.get("rounds", "12000"))
    rounds = max(100, min(rounds, 100000))
    digest = b"taskhub-workload"
    for _ in range(rounds):
        digest = hashlib.sha256(digest).digest()

    ensure_schema()
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS cnt FROM tasks;")
            count = cur.fetchone()["cnt"]
    finally:
        conn.close()

    return jsonify({
        "status": "ok",
        "rounds": rounds,
        "task_count": count,
        "checksum": digest.hex()[:16],
    }), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001)
