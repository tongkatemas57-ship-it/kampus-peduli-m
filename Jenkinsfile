pipeline {
    agent any
    options {
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timestamps()
        timeout(time: 25, unit: 'MINUTES')
    }
    triggers { githubPush() }
    stages {
        stage('Checkout SCM') {
            steps { checkout scm }
        }
        stage('Syntax & Integrity Test') {
            steps {
                sh 'docker compose config --quiet'
                sh 'docker compose build backend'
                sh 'docker compose run --rm --no-deps backend python -m py_compile app.py test_app.py'
                sh 'docker compose run --rm --no-deps backend python -m unittest -v test_app'
            }
        }
        stage('Build & Scale Deploy') {
            steps {
                sh 'docker compose up -d --build --scale backend=2 backend nginx'
                sh 'docker compose exec -T nginx nginx -t'
                sh 'docker compose ps'
            }
        }
        stage('Health Check Verification') {
            steps {
                sh '''
                  set -eu
                  for attempt in $(seq 1 30); do
                    if docker compose exec -T nginx curl -fsS http://127.0.0.1/health; then
                      echo
                      exit 0
                    fi
                    sleep 2
                  done
                  docker compose logs --tail=60 nginx backend
                  exit 1
                '''
            }
        }
    }
    post {
        success { echo 'Deployment berhasil dan health check lulus.' }
        failure { echo 'Pipeline gagal; periksa console log. Tahap deploy tidak dijalankan bila stage test gagal.' }
    }
}
