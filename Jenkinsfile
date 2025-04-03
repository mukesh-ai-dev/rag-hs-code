pipeline {
    agent any

    environment {
        PROJECT_DIR = "/var/www/html/Ai-training-platform"
        SONARQUBE_TOKEN = credentials('sonarqube')
    }

    stages {
        stage('Fetch Latest Changes') {
            steps {
                script {
                    withCredentials([usernamePassword(credentialsId: 'git_credentials', 
                        usernameVariable: 'GIT_USERNAME', passwordVariable: 'GIT_PASSWORD')]) {
                        sh """
                            cd ${PROJECT_DIR}
                            git remote set-url origin https://\${GIT_USERNAME}:\${GIT_PASSWORD}@github.com/finloge/Ai-training-platform.git
                            git fetch origin
                            git reset --hard origin/development
                        """
                    }
                }
            }
        }

        stage('Run Deployment Scripts') {
            steps {
                script {
                    sh """
                        cd ${PROJECT_DIR}
                        for script in env.sh gunicorn.sh nginx.sh; do 
                          [ -f "./$script" ] && bash ./$script || exit 1
                        done
                    """
                }
            }
        }

        stage('Restart Services') {
            steps {
                script {
                    sh "sudo systemctl restart nginx || true"
                    sh "sudo systemctl restart supervisor || true"
                }
            }
        }
        
        stage('SonarQube Analysis') {
            steps {
                script {
                    def scannerHome = tool 'SonarQube Scanner'
                    withSonarQubeEnv('SonarQube Server') {
                        sh """
                        ${scannerHome}/bin/sonar-scanner \
                        -Dsonar.projectKey=Ai-training-platform-dev-server \
                        -Dsonar.sources=. \
                        -Dsonar.host.url=http://44.210.87.214:9000 \
                        -Dsonar.login=${SONARQUBE_TOKEN}
                        """
                    }
                }
            }
        }
    }

    post {
        always {
            script {
                sh """
                sudo chmod -R 777 ${PROJECT_DIR}/storage || true
                sudo chown -R jenkins:www-data ${PROJECT_DIR}/storage || true
                """
            }
            emailext(
                subject: "${env.JOB_NAME} - Build ${env.BUILD_NUMBER} - ${currentBuild.result ?: 'SUCCESS'}",
                body: "Build completed successfully. Check logs in Jenkins.",
                to: 'akshay@finloge.com',
                mimeType: 'text/html'
            )
        }
        failure {
            echo "Pipeline execution failed!"
        }
    }
}
