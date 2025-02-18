#!/bin/bash
sudo cp -rf ai-training.socket /etc/systemd/system/
sudo cp -rf ai-training.service /etc/systemd/system/

sudo systemctl start ai-training
sudo systemctl enable ai-training
sudo systemctl status ai-training
sudo systemctl daemon-reload
sudo systemctl reload nginx
sudo systemctl restart nginx
sudo supervisorctl restart ai-training_group:ai-training
