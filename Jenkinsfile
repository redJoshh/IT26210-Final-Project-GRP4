// CI pipeline for the Automated Network Change Rollback Tool.
// A GitHub push triggers: Checkout -> Setup venv -> Lint -> Unit Tests
// -> Status Reporting. Runs on a Linux (sh) or Windows (bat) agent.

// Run a shell command on Linux/macOS agents, or a batch command on Windows.
def runCmd(String unixCmd, String windowsCmd) {
    if (isUnix()) {
        sh unixCmd
    } else {
        bat windowsCmd
    }
}

pipeline {
    agent any

    triggers {
        githubPush()
    }

    options {
        skipDefaultCheckout(true)
        timeout(time: 15, unit: 'MINUTES')
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }

    environment {
        FLAKE8_OPTS = '--max-line-length=100'
    }

    stages {
        stage('Checkout') {
            steps {
                script {
                    // Save the Git details for the build summary.
                    def scmVars = checkout scm
                    env.GIT_COMMIT = scmVars.GIT_COMMIT
                    env.GIT_BRANCH = scmVars.GIT_BRANCH
                }
            }
        }

        stage('Setup venv') {
            steps {
                script {
                    runCmd(
                        '''
                            python3 --version
                            python3 -m venv venv
                            venv/bin/python -m pip install --upgrade pip
                            venv/bin/python -m pip install -r requirements.txt flake8
                            mkdir -p reports
                        ''',
                        // bat only reports the last command's exit code,
                        // so each step stops the build if it fails.
                        '''
                            python --version || exit /b 1
                            python -m venv venv || exit /b 1
                            venv\\Scripts\\python -m pip install --upgrade pip || exit /b 1
                            venv\\Scripts\\python -m pip install -r requirements.txt flake8 || exit /b 1
                            if not exist reports mkdir reports
                        '''
                    )
                }
            }
        }

        stage('Lint') {
            steps {
                script {
                    runCmd(
                        '''
                            set +e
                            venv/bin/python -m flake8 $FLAKE8_OPTS src tests > reports/flake8.log 2>&1
                            status=$?
                            cat reports/flake8.log
                            exit $status
                        ''',
                        '''
                            venv\\Scripts\\python -m flake8 %FLAKE8_OPTS% src tests > reports\\flake8.log 2>&1
                            set STATUS=%ERRORLEVEL%
                            type reports\\flake8.log
                            exit /b %STATUS%
                        '''
                    )
                }
            }
        }

        stage('Unit Tests') {
            steps {
                script {
                    runCmd(
                        '''
                            set +e
                            venv/bin/python -m unittest discover -s tests -v > reports/unit-tests.log 2>&1
                            status=$?
                            cat reports/unit-tests.log
                            exit $status
                        ''',
                        '''
                            venv\\Scripts\\python -m unittest discover -s tests -v > reports\\unit-tests.log 2>&1
                            set STATUS=%ERRORLEVEL%
                            type reports\\unit-tests.log
                            exit /b %STATUS%
                        '''
                    )
                }
            }
        }

        stage('Status Reporting') {
            steps {
                script {
                    def summary = """Build: ${env.JOB_NAME} #${env.BUILD_NUMBER}
Branch: ${env.BRANCH_NAME ?: env.GIT_BRANCH ?: 'unknown'}
Commit: ${env.GIT_COMMIT ?: 'unknown'}
Lint: PASSED
Unit tests: PASSED
URL: ${env.BUILD_URL}
"""
                    writeFile file: 'reports/build-summary.txt', text: summary
                    echo summary
                }
            }
        }
    }

    post {
        always {
            // Keep the lint and test output with every build, pass or fail.
            archiveArtifacts artifacts: 'reports/*', allowEmptyArchive: true
        }
        success {
            echo 'Pipeline PASSED: lint clean and all unit tests succeeded.'
        }
        failure {
            echo 'Pipeline FAILED: see reports/flake8.log or reports/unit-tests.log in the build artifacts.'
        }
    }
}
