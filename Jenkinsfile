pipeline {
    agent any

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Setup Environment') {
            steps {
                sh '''
                    python3 -m venv venv
                    . venv/bin/activate
                    pip install --upgrade pip
                    pip install -r requirements.txt
                '''
            }
        }

        stage('Run Unit Tests') {
            steps {
                sh '''
                    . venv/bin/activate
                    python3 -m unittest discover -s tests -v
                '''
            }
        }
    }

    post {
        success {
            echo 'Pipeline PASSED: All unit tests succeeded.'
        }
        failure {
            echo 'Pipeline FAILED: Check unit test logs for details.'
        }
    }
}