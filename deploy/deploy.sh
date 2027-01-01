#!/usr/bin/env bash
# Rebuild and restart the application after updating the code on the server.
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$APP_DIR"

sudo docker compose --env-file deploy/.env.production up -d --build
sudo docker image prune -f
sudo docker compose --env-file deploy/.env.production ps
