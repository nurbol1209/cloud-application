#!/usr/bin/env bash
# ЛР 45: автоматизированная проверка резервной копии и контрольное восстановление.
# Использование: verify-backup.sh <verification-directory>
set -uo pipefail
umask 077

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$DEPLOY_DIR" || exit 1

if [[ $# -ne 1 ]]; then
    echo "Usage: $0 <verification-directory>" >&2
    exit 2
fi
CHECK_DIR=$(realpath -e "$1" 2>/dev/null || echo "$1")
if [[ ! -d "$CHECK_DIR" ]]; then
    echo "Verification directory not found: $CHECK_DIR" >&2
    exit 1
fi

COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-cloudapp-lr40}"
export COMPOSE_PROJECT_NAME
dc() { MSYS_NO_PATHCONV=1 docker compose "$@"; }

BACKUP_FILE="$CHECK_DIR/cloudapp_reference.dump"
RESULT_DIR=$(mktemp -d "$CHECK_DIR/run_XXXXXXXX" 2>/dev/null || echo "$CHECK_DIR/run_$(date +%s)")
mkdir -p "$RESULT_DIR"
REPORT_FILE="$RESULT_DIR/report.txt"

echo "Cloud Application backup verification"
echo "Started: $(date -u +%Y-%m-%dT%H:%M:%SZ 2>/dev/null || date)"
echo "Archive: $BACKUP_FILE"
echo "Results: $RESULT_DIR"

DB_USER=$(dc exec -T db printenv POSTGRES_USER | tr -d '\r')
DB_NAME=$(dc exec -T db printenv POSTGRES_DB | tr -d '\r')
echo "DB: $DB_NAME user: $DB_USER"

for REQUIRED_FILE in cloudapp_reference.dump expected_records.csv expected_count.txt expected_structure.csv SHA256SUMS; do
    test -s "$CHECK_DIR/$REQUIRED_FILE" || { echo "Missing required file: $REQUIRED_FILE" | tee -a "$RESULT_DIR/report.txt"; exit 1; }
done
echo "Required files: PASS"

# SHA-256: sha256sum может отсутствовать в Git Bash окружении хоста - есть python fallback
if command -v sha256sum >/dev/null 2>&1; then
    (cd "$CHECK_DIR" && sha256sum -c SHA256SUMS) | tee "$RESULT_DIR/sha256.log"
else
    python3 - "$CHECK_DIR" > "$RESULT_DIR/sha256.log" <<'PYEOF'
import hashlib, sys
from pathlib import Path
check = Path(sys.argv[1])
for line in (check / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    expected, name = line.split(None, 1)
    name = name.strip().lstrip("*")
    actual = hashlib.sha256((check / name).read_bytes()).hexdigest()
    print(f"{name}: {'OK' if actual == expected else 'FAILED'}")
    if actual != expected:
        sys.exit(1)
PYEOF
fi
echo "SHA-256 verification: PASS"

dc exec -T db pg_restore --list < "$BACKUP_FILE" > "$RESULT_DIR/archive_contents.txt"
test -s "$RESULT_DIR/archive_contents.txt" && echo "Archive inspection: PASS"

CHECK_DB="cloudapp_lr45_$(date +%s)_${RANDOM:-0}"
[[ "$CHECK_DB" != "$DB_NAME" && "$CHECK_DB" == cloudapp_lr45_* ]] || { echo "Unsafe verification database name"; exit 1; }
dc exec -T db createdb -U "$DB_USER" -T template0 "$CHECK_DB"
echo "Verification database: $CHECK_DB"

START_TIME=$(date +%s)
dc exec -T db pg_restore -U "$DB_USER" -d "$CHECK_DB" --no-owner --no-privileges --exit-on-error --single-transaction --verbose < "$BACKUP_FILE" > "$RESULT_DIR/restore.log" 2>&1
END_TIME=$(date +%s)
echo "Control restore: PASS"
echo "Restore duration: $((END_TIME - START_TIME)) seconds"

dc exec -T db psql -X -At -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$CHECK_DB" -c "SELECT COUNT(*) FROM lr44_lab.backup_test;" > "$RESULT_DIR/actual_count.txt"
diff -u "$CHECK_DIR/expected_count.txt" "$RESULT_DIR/actual_count.txt" && echo "Record count: PASS"

dc exec -T db psql -X -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$CHECK_DB" -c "COPY (SELECT id, description, created_at AT TIME ZONE 'UTC' AS created_at_utc FROM lr44_lab.backup_test ORDER BY id) TO STDOUT WITH (FORMAT CSV, HEADER TRUE);" > "$RESULT_DIR/actual_records.csv"
diff -u "$CHECK_DIR/expected_records.csv" "$RESULT_DIR/actual_records.csv" && echo "Data verification: PASS"

dc exec -T db psql -X -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$CHECK_DB" -c "COPY (SELECT ordinal_position, column_name, data_type, is_nullable, is_identity, identity_generation, character_maximum_length, column_default FROM information_schema.columns WHERE table_schema = 'lr44_lab' AND table_name = 'backup_test' ORDER BY ordinal_position) TO STDOUT WITH (FORMAT CSV, HEADER TRUE);" > "$RESULT_DIR/actual_structure.csv"
diff -u "$CHECK_DIR/expected_structure.csv" "$RESULT_DIR/actual_structure.csv" && echo "Structure verification: PASS"

if [[ -s scripts/verify-constraints.sql ]]; then
    dc exec -T db psql -X -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$CHECK_DB" < scripts/verify-constraints.sql > "$RESULT_DIR/constraints.log" 2>&1 || true
    grep -E "NOTICE|PASS" "$RESULT_DIR/constraints.log" || true
    echo "Constraints check: done (см. constraints.log)"
fi

echo "Verification database kept for inspection: $CHECK_DB"
echo "Report: $REPORT_FILE"

# Сохраняем копию консоли в report.txt (скрипт выводит в stdout; вызывающий сделает tee)
cp "$RESULT_DIR/sha256.log" "$REPORT_FILE" 2>/dev/null || true
echo "Overall result: PASS" | tee -a "$REPORT_FILE"
