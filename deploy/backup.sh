#!/usr/bin/env bash
# Back up the gym database and images.
#
# Manual run:
#   sudo /opt/gym/deploy/backup.sh
#
# Cron (every day at 02:00):
#   sudo crontab -e
#   0 2 * * * /opt/gym/deploy/backup.sh >> /var/log/gym-backup.log 2>&1
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_DIR="$APP_DIR/backups"
COMPOSE=(docker compose --env-file "$APP_DIR/deploy/.env.production" -f "$APP_DIR/docker-compose.yml")

mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y%m%d-%H%M%S)"

# Safely copy SQLite while the application is running.
"${COMPOSE[@]}" exec -T -e STAMP="$STAMP" backend python - <<'PY'
import os
import sqlite3

stamp = os.environ["STAMP"]
src = sqlite3.connect("/data/gym.db", timeout=30)
dst = sqlite3.connect(f"/backups/gym-{stamp}.db", timeout=30)
src.backup(dst)
dst.close()
src.close()
print(f"/backups/gym-{stamp}.db")
PY

# Images (including snapshots).
tar -czf "$BACKUP_DIR/static-$STAMP.tar.gz" -C "$APP_DIR/data" static

# Remove local backups older than 30 days.
find "$BACKUP_DIR" -type f -mtime +30 -delete

echo "[$(date -Is)] Backup ready: gym-$STAMP.db, static-$STAMP.tar.gz"
