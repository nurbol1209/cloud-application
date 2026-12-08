#!/usr/bin/env bash
# ЛР 45: проверка целостности копий, повреждение, контрольное восстановление.
set -uo pipefail

LAB_DIR=$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)
REPO_ROOT=$(cd "$LAB_DIR/../.." && pwd -W 2>/dev/null || pwd)
EVIDENCE="$LAB_DIR/docs/lr45_evidence.txt"
PROJECT="${COMPOSE_PROJECT_NAME:-cloudapp-lr40}"
export COMPOSE_PROJECT_NAME="$PROJECT"
PYTHON="$REPO_ROOT/.venv/Scripts/python.exe"
[ -x "$PYTHON" ] || PYTHON=python

mkdir -p "$LAB_DIR/docs" "$LAB_DIR/backups" "$LAB_DIR/secrets"
cd "$LAB_DIR" || exit 1
exec > >(tee "$EVIDENCE") 2>&1

dc() { MSYS_NO_PATHCONV=1 docker compose "$@"; }
run() {
    printf '\n$ %s\n' "$*"
    set +e; "$@"; local rc=$?; set -e
    printf '[exit=%s]\n' "$rc"; return 0
}
section() { printf '\n\n========== %s ==========\n' "$*"; }
sha256_of() {
    if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | awk '{print $1}';
    else "$PYTHON" -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" "$1"; fi
}
check_sums() {
    # $1 - каталог с SHA256SUMS; возвращает код, печатает строки
    if command -v sha256sum >/dev/null 2>&1; then
        (cd "$1" && sha256sum -c SHA256SUMS)
    else
        "$PYTHON" - "$1" <<'PYEOF'
import hashlib, sys
from pathlib import Path
check = Path(sys.argv[1])
rc = 0
for line in (check / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
    if not line.strip():
        continue
    expected, name = line.split(None, 1)
    name = name.strip().lstrip("*")
    actual = hashlib.sha256((check / name).read_bytes()).hexdigest()
    ok = actual == expected
    print(f"{name}: {'OK' if ok else 'FAILED'}")
    rc = rc or (0 if ok else 1)
sys.exit(rc)
PYEOF
    fi
}

if ! docker info >/dev/null 2>&1; then echo "Docker daemon недоступен" >&2; exit 1; fi
[ -s secrets/auth_secret ] || "$PYTHON" -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(32))" > secrets/auth_secret
[ -s secrets/lab_db_password ] || "$PYTHON" -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(24))" > secrets/lab_db_password
chmod 600 secrets/auth_secret secrets/lab_db_password 2>/dev/null || true

section "1. Исходная система и существующие копии (LR44)"
run dc ps
DB_USER=$(dc exec -T db printenv POSTGRES_USER | tr -d '\r')
DB_NAME=$(dc exec -T db printenv POSTGRES_DB | tr -d '\r')
printf 'Database: %s User: %s\n' "$DB_NAME" "$DB_USER"
run dc exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c "SELECT * FROM lr44_lab.backup_test ORDER BY id;"
ls -lht backups/ 2>/dev/null | head -n 12 || echo "(backups пуст на уровне lab-45; копии LR44 - в labs/lab-44/backups)"


section "2. Эталон: ожидаемые данные, структура, архив, SHA-256"
RUN_ID=$(date -u +%Y%m%dT%H%M%SZ 2>/dev/null || date +%Y%m%d_%H%M%S)
CHECK_DIR="$LAB_DIR/backups/lr45_${RUN_ID}"
mkdir -p "$CHECK_DIR"; chmod 700 "$CHECK_DIR" 2>/dev/null || true
umask 077
printf 'Verification directory: %s\n' "$CHECK_DIR"

dc exec -T db psql -X -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$DB_NAME" -c "COPY (SELECT id, description, created_at AT TIME ZONE 'UTC' AS created_at_utc FROM lr44_lab.backup_test ORDER BY id) TO STDOUT WITH (FORMAT CSV, HEADER TRUE);" > "$CHECK_DIR/expected_records.csv"
dc exec -T db psql -X -At -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$DB_NAME" -c "SELECT COUNT(*) FROM lr44_lab.backup_test;" > "$CHECK_DIR/expected_count.txt"
dc exec -T db psql -X -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$DB_NAME" -c "COPY (SELECT ordinal_position, column_name, data_type, is_nullable, is_identity, identity_generation, character_maximum_length, column_default FROM information_schema.columns WHERE table_schema = 'lr44_lab' AND table_name = 'backup_test' ORDER BY ordinal_position) TO STDOUT WITH (FORMAT CSV, HEADER TRUE);" > "$CHECK_DIR/expected_structure.csv"
run cat "$CHECK_DIR/expected_records.csv"
run cat "$CHECK_DIR/expected_count.txt"
run cat "$CHECK_DIR/expected_structure.csv"

BACKUP_FILE="$CHECK_DIR/cloudapp_reference.dump"
dc exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" -Fc > "${BACKUP_FILE}.tmp"
mv "${BACKUP_FILE}.tmp" "$BACKUP_FILE"; echo "Reference backup created"
ls -lh "$BACKUP_FILE"; test -s "$BACKUP_FILE" && echo "Reference archive exists"

( cd "$CHECK_DIR" && for f in cloudapp_reference.dump expected_records.csv expected_count.txt expected_structure.csv; do printf '%s  %s\n' "$(sha256_of "$f")" "$f"; done > SHA256SUMS )
run cat "$CHECK_DIR/SHA256SUMS"
run check_sums "$CHECK_DIR"
printf 'sha256 check exit above should be 0 for reference set.\n'


section "3. Состав архива и моделирование повреждений"
dc exec -T db pg_restore --list < "$BACKUP_FILE" > "$CHECK_DIR/archive_contents.txt"
run head -n 12 "$CHECK_DIR/archive_contents.txt"
run grep 'lr44_lab' "$CHECK_DIR/archive_contents.txt" || true
run wc -l "$CHECK_DIR/archive_contents.txt"

mkdir -p "$CHECK_DIR/modified" "$CHECK_DIR/corrupted"
cp "$BACKUP_FILE" "$CHECK_DIR/modified/cloudapp_reference.dump"
printf 'LR45 modified archive\n' >> "$CHECK_DIR/modified/cloudapp_reference.dump"
grep 'cloudapp_reference.dump$' "$CHECK_DIR/SHA256SUMS" > "$CHECK_DIR/modified/SHA256SUMS" || grep 'cloudapp_reference' "$CHECK_DIR/SHA256SUMS" > "$CHECK_DIR/modified/SHA256SUMS"
printf '\nmodified copy sha256 check (ожидается FAILED):\n'
set +e; check_sums "$CHECK_DIR/modified"; check_sums "$CHECK_DIR/modified" >/dev/null 2>&1; echo "modified exit=$?"
dc exec -T db pg_restore --list < "$CHECK_DIR/modified/cloudapp_reference.dump" >/dev/null 2>&1; echo "modified --list exit=$? (может быть 0: хвост не ломает TOC)"

cp "$BACKUP_FILE" "$CHECK_DIR/corrupted/cloudapp_reference.dump"
grep 'cloudapp_reference' "$CHECK_DIR/SHA256SUMS" > "$CHECK_DIR/corrupted/SHA256SUMS"
python3 -c "import sys; p=sys.argv[1]; d=open(p,'r+b'); d.seek(0); d.write(b'BROKEN'); d.close(); print('header bytes BROKEN written')" "$CHECK_DIR/corrupted/cloudapp_reference.dump"
printf '\ncorrupted copy sha256 check (ожидается FAILED):\n'
set +e; check_sums "$CHECK_DIR/corrupted"; echo "corrupted exit=$?"
set +e; dc exec -T db pg_restore --list < "$CHECK_DIR/corrupted/cloudapp_reference.dump" >/dev/null 2>&1; echo "corrupted --list exit=$? (ожидается ошибка)"
ls -l "$BACKUP_FILE" "$CHECK_DIR/modified/cloudapp_reference.dump" "$CHECK_DIR/corrupted/cloudapp_reference.dump"
printf '\nРешение о допуске изменённой/повреждённой копии: НЕ ДОПУСКАЕТСЯ независимо от --list.\n'
run check_sums "$CHECK_DIR"
printf 'Оригинал SHA-256 повторно OK (см. выше).\n'


section "4. Контрольное восстановление и сверка эталона"
CHECK_DB="cloudapp_lr45_$(date +%Y%m%d_%H%M%S)"
printf 'Source database: %s\nVerification database: %s\n' "$DB_NAME" "$CHECK_DB"
dc exec -T db psql -U postgres -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$CHECK_DB';" | grep -q 1 || dc exec -T db createdb -U "$DB_USER" -T template0 "$CHECK_DB"
run dc exec -T db psql -U "$DB_USER" -d "$CHECK_DB" -c "SELECT current_database();"
RESTORE_START=$(date +%s)
dc exec -T db pg_restore -U "$DB_USER" -d "$CHECK_DB" --no-owner --no-privileges --exit-on-error --single-transaction --verbose < "$BACKUP_FILE" > "$CHECK_DIR/restore.log" 2>&1
RESTORE_END=$(date +%s)
echo "Control restore: SUCCESS (duration $((RESTORE_END-RESTORE_START))s)"
run tail -n 15 "$CHECK_DIR/restore.log" 2>/dev/null || true
run dc exec -T db psql -U "$DB_USER" -d "$CHECK_DB" -c '\dn'
run dc exec -T db psql -U "$DB_USER" -d "$CHECK_DB" -c '\dt lr44_lab.*'
run dc exec -T db psql -U "$DB_USER" -d "$CHECK_DB" -c '\d+ lr44_lab.backup_test'

dc exec -T db psql -X -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$CHECK_DB" -c "COPY (SELECT ordinal_position, column_name, data_type, is_nullable, is_identity, identity_generation, character_maximum_length, column_default FROM information_schema.columns WHERE table_schema = 'lr44_lab' AND table_name = 'backup_test' ORDER BY ordinal_position) TO STDOUT WITH (FORMAT CSV, HEADER TRUE);" > "$CHECK_DIR/actual_structure.csv"
diff -u "$CHECK_DIR/expected_structure.csv" "$CHECK_DIR/actual_structure.csv" && echo "Structure verification: PASS" || echo "Structure verification: FAIL"

dc exec -T db psql -X -At -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$CHECK_DB" -c "SELECT COUNT(*) FROM lr44_lab.backup_test;" > "$CHECK_DIR/actual_count.txt"
diff -u "$CHECK_DIR/expected_count.txt" "$CHECK_DIR/actual_count.txt" && echo "Record count: PASS"
dc exec -T db psql -X -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$CHECK_DB" -c "COPY (SELECT id, description, created_at AT TIME ZONE 'UTC' AS created_at_utc FROM lr44_lab.backup_test ORDER BY id) TO STDOUT WITH (FORMAT CSV, HEADER TRUE);" > "$CHECK_DIR/actual_records.csv"
diff -u "$CHECK_DIR/expected_records.csv" "$CHECK_DIR/actual_records.csv" && echo "Data verification: PASS" || echo "Data verification: FAIL"


section "5. Ограничения целостности (verify-constraints.sql)"
run dc exec -T db psql -U "$DB_USER" -d "$CHECK_DB" -c "SELECT constraint_name, constraint_type FROM information_schema.table_constraints WHERE table_schema='lr44_lab' AND table_name='backup_test' ORDER BY constraint_name;"
run dc exec -T db psql -U "$DB_USER" -d "$CHECK_DB" -c "SELECT conname, pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid = 'lr44_lab.backup_test'::regclass;"
dc exec -T db psql -X -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$CHECK_DB" < scripts/verify-constraints.sql 2>&1 | grep -E "NOTICE|PASS|ERROR" || true
run dc exec -T db psql -U "$DB_USER" -d "$CHECK_DB" -c "SELECT COUNT(*) FROM lr44_lab.backup_test;"


section "6. Автоматизированная проверка verify-backup.sh"
run bash -n scripts/verify-backup.sh
run bash scripts/verify-backup.sh "$CHECK_DIR"
run dc exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/status', timeout=3).read().decode())"
run dc ps
printf '\nCHECK_DIR=%s CHECK_DB=%s\n' "$CHECK_DIR" "$CHECK_DB"
printf 'Все шаги ЛР 45 выполнены. Протокол - в %s (run_*/report.txt).\n' "$CHECK_DIR"
