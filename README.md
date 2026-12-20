# TaskHub - Automated Microservices CI/CD, Kubernetes, and Monitoring System

**Course:** CSC418 - DevOps for Cloud Computing (CLO5)  
**Student:** Muhammad Usman (`FA23-BSE-082`)  
**Department:** Department of Computer Science, COMSATS University Islamabad

## Overview
TaskHub is a distributed microservices web application consisting of three Python/Flask microservices and a PostgreSQL database:
- **frontend** (port 5000 / NodePort 30080): Serves the web interface and proxies task/analytics requests.
- **task-service** (port 5001): Manages task CRUD operations in PostgreSQL and exposes `/api/workload` for load testing.
- **analytics-service** (port 5002): Aggregates task statistics by status and priority from `task-service`.
- **PostgreSQL 15** (port 5432): Persistent data store backed by Kubernetes `PersistentVolume` and `PersistentVolumeClaim`.

## CI/CD & Monitoring Stack
- **Jenkins** on AWS EC2 (`m7i-flex.large`, Ubuntu 24.04) triggered automatically via GitHub Webhooks.
- **Docker & DockerHub** (`usmankk/taskhub-*`) for containerized builds, testing, and image distribution.
- **Kubernetes (Minikube)** with rolling updates, liveness/readiness probes, and Horizontal Pod Autoscaling (`task-service-hpa`).
- **Prometheus, kube-state-metrics, and Grafana** for cluster and application observability.
- **Selenium WebDriver & Locust** for automated functional testing and load evaluation.

## Pipeline Trigger
Automated CI/CD builds are triggered via GitHub Webhooks on every push to `main`.

