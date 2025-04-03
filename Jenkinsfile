pipeline {
    agent any

    environment {
        PROJECT_DIR = "/var/www/html/Ai-training-platform"
        SONARQUBE_TOKEN = credentials('sonarqube')
    }

    stages {
        stage('Fix Initial Permissions') {
            steps {
                script {
                    sh '''
                    sudo chmod -R 777 ${PROJECT_DIR} || true
                    sudo chown -R jenkins:www-data ${PROJECT_DIR} || true
                    '''
                }
            }
        }
        
        stage('Fetch Latest Changes') {
            steps {
                script {
                    echo "Fetching latest changes from GitHub..."
                    withCredentials([usernamePassword(credentialsId: 'git_credentials', 
                        usernameVariable: 'GIT_USERNAME', passwordVariable: 'GIT_PASSWORD')]) {
                        
                        sh """
                            cd ${PROJECT_DIR}
                            git remote -v | grep origin || git remote add origin https://\${GIT_USERNAME}:\${GIT_PASSWORD}@github.com/finloge/Ai-training-platform.git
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
                    echo "Running deployment scripts..."
                    sh """
                        cd ${PROJECT_DIR}
                        for script in env.sh gunicorn.sh nginx.sh; do 
                          if [ -f "./$script" ]; then 
                            echo "Running $script..."
                            bash ./$script || { echo "$script execution failed! Exiting."; exit 1; }
                          else 
                            echo "$script not found! Exiting."
                            exit 1
                          fi
                        done
                    """
                }
            }
        }

        stage('Restart Services') {
            steps {
                script {
                    echo "Restarting Nginx and Supervisor..."
                    sh "sudo systemctl restart nginx || echo 'Failed to restart Nginx'"
                    sh "sudo systemctl restart supervisor || echo 'Failed to restart Supervisor'"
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
            node {
                script {
                    sh '''
                    sudo chmod -R 777 ${PROJECT_DIR} || true
                    sudo chown -R jenkins:www-data ${PROJECT_DIR} || true
                    sudo chmod -R 777 ${PROJECT_DIR}/storage || true
                    sudo chown -R jenkins:www-data ${PROJECT_DIR}/storage || true
                    '''
                }
            }
            script {
                def jobName = env.JOB_NAME
                def buildNumber = env.BUILD_NUMBER
                def pipelineStatus = currentBuild.result ?: 'SUCCESS'
                def bannerColor = pipelineStatus.toUpperCase() == 'SUCCESS' ? 'green' : 'red'

                def body = """
                    <html>
                        <body>
                            <div style="border: 4px solid ${bannerColor}; padding: 10px;">
                                <h2>${jobName} - Build ${buildNumber}</h2>
                                <div style="background-color: ${bannerColor}; padding: 10px;">
                                    <h3 style="color: white;">Pipeline Status: ${pipelineStatus.toUpperCase()}</h3>
                                </div>
                                <p>Build completed successfully. Check logs in Jenkins.</p>
                            </div>
                        </body>
                    </html>
                """

                emailext(
                    subject: "${jobName} - Build ${buildNumber} - ${pipelineStatus.toUpperCase()}",
                    body: body,
                    to: 'akshay@finloge.com',
                    from: 'soumyajit.rout@finloge.com',
                    replyTo: 'soumyajit.rout@finloge.com',
                    mimeType: 'text/html'
                )
            }
        }
        failure {
            echo "Pipeline execution failed!"
        }
    }
}
