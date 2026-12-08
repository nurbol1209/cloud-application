#!/usr/bin/env bash
# ЛР 44: автоматизированное резервное копирование PostgreSQL (Custom -Fc + SHA-256).
set -Eeuo pipefail
umask 077
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_DIR"
COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-cloudapp-lr40}"
export COMPOSE_PROJECT_NAME
dc() { MSYS_NO_PATHCONV=1 docker compose "$@"; }
BACKUP_DIR="$PROJECT_DIR/backups"; mkdir -p "$BACKUP_DIR"; chmod 700 "$BACKUP_DIR" 2>/dev/null || true
DB_USER=$(dc exec -T db printenv POSTGRES_USER | tr -d '\r')
DB_NAME=$(dc exec -T db printenv POSTGRES_DB | tr -d '\r')
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/cloudapp_${DATE}.dump"
TEMP_FILE="${BACKUP_FILE}.tmp"
trap 'rm -f "$TEMP_FILE"' EXIT
echo "Starting database backup (project=$COMPOSE_PROJECT_NAME, db=$DB_NAME)..."
dc exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" -Fc > "$TEMP_FILE"
test -s "$TEMP_FILE"
dc exec -T db pg_restore --list < "$TEMP_FILE" > /dev/null
mv "$TEMP_FILE" "$BACKUP_FILE"; trap - EXIT
if command -v sha256sum >/dev/null 2>&1; then
  (cd "$BACKUP_DIR" && sha256sum "$(basename "$BACKUP_FILE")" > "$(basename "$BACKUP_FILE").sha256")
else
  python -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest(), sys.argv[2])" "$BACKUP_FILE" "$(basename "$BACKUP_FILE")" > "${BACKUP_FILE}.sha256"
fi
echo "Backup completed successfully"; echo "File: $BACKUP_FILE"; ls -lh "$BACKUP_FILE"; cat "${BACKUP_FILE}.sha256"
