#!/bin/bash
sudo cp -rf ai-training.conf /etc/supervisor/conf.d/
sudo supervisorctl reread
sudo supervisorctl update
sudo supervisorctl status

echo "Supervisor configured"
