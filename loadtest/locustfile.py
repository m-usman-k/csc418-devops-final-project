from locust import HttpUser, task, between


class TaskHubUser(HttpUser):
    wait_time = between(0.2, 0.8)

    @task(2)
    def view_homepage(self):
        self.client.get("/")

    @task(2)
    def list_tasks_api(self):
        self.client.get("/api/tasks")

    @task(1)
    def view_analytics_api(self):
        self.client.get("/api/analytics")

    @task(5)
    def trigger_cpu_workload(self):
        self.client.get("/api/workload?rounds=18000")
