pipeline {
    agent any

    parameters {
        string(name: 'IMAGE_TAG', defaultValue: 'v2.0', description: 'Docker image tag to build and deploy')
        booleanParam(name: 'RUN_CLEANUP', defaultValue: false, description: 'Clean up Docker images/containers and Kubernetes resources after verification')
        string(name: 'CLEANUP_DELAY', defaultValue: '30', description: 'Delay in seconds before executing cleanup actions')
    }

    environment {
        DOCKERHUB_USER = 'usmankk'
        IMAGE_TAG      = "${params.IMAGE_TAG}"
        STAGING_PORT   = '8090'
    }

    stages {
        stage('Code Fetch') {
            steps {
                script {
                    def scmVars = checkout scm
                    echo "=== Code Fetch Status ==="
                    echo "Repository URL : ${scmVars.GIT_URL ?: 'https://github.com/m-usman-k/csc418-devops-final-project.git'}"
                    echo "Current Branch : ${scmVars.GIT_BRANCH ?: 'main'}"
                    echo "Commit Hash    : ${scmVars.GIT_COMMIT ?: 'HEAD'}"
                    echo "Checkout Status: SUCCESS"
                    sh 'git status -s && git log -1 --oneline'
                }
            }
        }

        stage('Code Build') {
            agent {
                docker {
                    image 'python:3.11-slim'
                    reuseNode true
                }
            }
            environment {
                HOME = '/tmp'
            }
            steps {
                sh '''
                    set -e
                    for svc in task-service analytics-service frontend; do
                        echo "Building and verifying dependencies for $svc..."
                        python -m pip install --no-cache-dir --user -r services/$svc/requirements.txt
                        python -m py_compile services/$svc/app.py
                    done
                '''
            }
        }

        stage('Code Unit Testing') {
            agent {
                docker {
                    image 'python:3.11-slim'
                    reuseNode true
                }
            }
            environment {
                HOME = '/tmp'
            }
            steps {
                sh '''
                    set -e
                    mkdir -p test-results/unit
                    for svc in task-service analytics-service frontend; do
                        echo "Running pytest for $svc..."
                        python -m pip install --no-cache-dir --user -r services/$svc/requirements.txt
                        PYTHONPATH=services/$svc python -m pytest services/$svc/tests -v --junitxml=test-results/unit/${svc}-junit.xml
                    done
                '''
            }
            post {
                always {
                    junit 'test-results/unit/*.xml'
                }
            }
        }

        stage('Docker Image Creation') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-creds', usernameVariable: 'DH_USER', passwordVariable: 'DH_PASS')]) {
                    sh '''
                        set -e
                        echo "$DH_PASS" | docker login -u "$DH_USER" --password-stdin
                        for svc in task-service analytics-service frontend; do
                            docker build -t ${DOCKERHUB_USER}/taskhub-${svc}:${IMAGE_TAG} -t ${DOCKERHUB_USER}/taskhub-${svc}:build-${BUILD_NUMBER} services/${svc}
                            docker push ${DOCKERHUB_USER}/taskhub-${svc}:${IMAGE_TAG}
                            docker push ${DOCKERHUB_USER}/taskhub-${svc}:build-${BUILD_NUMBER}
                        done
                    '''
                }
            }
        }

        stage('Functional Testing') {
            steps {
                sh '''
                    set -e
                    mkdir -p test-results/functional test-results/screenshots
                    docker compose -f docker-compose.staging.yml down -v || true
                    DOCKERHUB_USER=${DOCKERHUB_USER} IMAGE_TAG=${IMAGE_TAG} docker compose -f docker-compose.staging.yml up -d
                    echo "Waiting for staging application on port ${STAGING_PORT}..."
                    for i in $(seq 1 30); do
                        if curl -sf http://localhost:${STAGING_PORT}/health >/dev/null; then
                            break
                        fi
                        sleep 2
                    done
                    curl -sf http://localhost:${STAGING_PORT}/health

                    docker build -t taskhub-selenium-tests:latest tests/functional
                    docker run --rm --network host \
                        -e BASE_URL=http://localhost:${STAGING_PORT} \
                        -v "$(pwd)":/workspace \
                        taskhub-selenium-tests:latest \
                        pytest tests/functional/test_e2e_selenium.py -v --junitxml=test-results/functional/selenium-junit.xml
                '''
            }
            post {
                always {
                    sh 'docker compose -f docker-compose.staging.yml down -v || true'
                    junit allowEmptyResults: true, testResults: 'test-results/functional/*.xml'
                    archiveArtifacts artifacts: 'test-results/screenshots/*.png', allowEmptyArchive: true
                }
            }
        }

        stage('Kubernetes Deployment') {
            steps {
                sh '''
                    set -e
                    kubectl apply -f k8s/namespace.yaml
                    kubectl apply -f k8s/postgres-secret.yaml
                    kubectl apply -f k8s/postgres-pv-pvc.yaml
                    kubectl apply -f k8s/postgres-deployment.yaml
                    kubectl rollout status deployment/postgres -n taskhub --timeout=120s

                    sed "s|:v1.0|:${IMAGE_TAG}|g" k8s/task-service.yaml | kubectl apply -f -
                    sed "s|:v1.0|:${IMAGE_TAG}|g" k8s/analytics-service.yaml | kubectl apply -f -
                    sed "s|:v1.0|:${IMAGE_TAG}|g" k8s/frontend.yaml | kubectl apply -f -
                    kubectl apply -f k8s/hpa.yaml

                    kubectl set env deployment/frontend -n taskhub APP_VERSION=${IMAGE_TAG}
                    kubectl rollout status deployment/task-service -n taskhub --timeout=120s
                    kubectl rollout status deployment/analytics-service -n taskhub --timeout=120s
                    kubectl rollout status deployment/frontend -n taskhub --timeout=120s

                    kubectl get all,pv,pvc,hpa -n taskhub
                '''
            }
        }

        stage('Prometheus and Grafana Monitoring') {
            steps {
                sh '''
                    set -e
                    kubectl apply -f monitoring/namespace.yaml
                    kubectl apply -f monitoring/kube-state-metrics.yaml
                    kubectl apply -f monitoring/prometheus-rbac.yaml
                    kubectl apply -f monitoring/prometheus-configmap.yaml
                    kubectl apply -f monitoring/prometheus-deployment.yaml
                    kubectl apply -f monitoring/grafana-datasource.yaml
                    kubectl apply -f monitoring/grafana-dashboard-configmap.yaml
                    kubectl apply -f monitoring/grafana-deployment.yaml

                    kubectl rollout status deployment/kube-state-metrics -n monitoring --timeout=120s
                    kubectl rollout status deployment/prometheus -n monitoring --timeout=120s
                    kubectl rollout status deployment/grafana -n monitoring --timeout=120s

                    kubectl get all -n monitoring
                '''
            }
        }

        stage('Cleanup') {
            steps {
                script {
                    if (params.RUN_CLEANUP) {
                        echo "Waiting ${params.CLEANUP_DELAY}s before cleanup for verification..."
                        sleep time: (params.CLEANUP_DELAY as Integer), unit: 'SECONDS'
                        sh '''
                            docker compose -f docker-compose.staging.yml down -v || true
                            for svc in task-service analytics-service frontend; do
                                docker rmi -f ${DOCKERHUB_USER}/taskhub-${svc}:${IMAGE_TAG} ${DOCKERHUB_USER}/taskhub-${svc}:build-${BUILD_NUMBER} || true
                            done
                            docker rmi -f taskhub-selenium-tests:latest || true
                            kubectl delete namespace taskhub --ignore-not-found=true
                            kubectl delete namespace monitoring --ignore-not-found=true
                            kubectl delete pv postgres-pv --ignore-not-found=true
                        '''
                    } else {
                        echo "RUN_CLEANUP is false. Keeping Kubernetes deployment and monitoring stack live for evaluation."
                    }
                }
            }
        }
    }

    post {
        success {
            echo "Pipeline completed successfully for build ${BUILD_NUMBER} (tag ${IMAGE_TAG})."
        }
        failure {
            echo "Pipeline failed at build ${BUILD_NUMBER}."
        }
    }
}
