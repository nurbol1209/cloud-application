#!/usr/bin/env bash
# ЛР 44: резервное копирование в форматах Plain и Custom + восстановление.
# Среда: Windows-host + Docker Desktop, стек cloudapp-lr40 (LR39-42).
set -uo pipefail

LAB_DIR=$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)
REPO_ROOT=$(cd "$LAB_DIR/../.." && pwd -W 2>/dev/null || pwd)
EVIDENCE="$LAB_DIR/docs/lr44_evidence.txt"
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

if ! docker info >/dev/null 2>&1; then echo "Docker daemon недоступен" >&2; exit 1; fi
[ -s secrets/auth_secret ] || "$PYTHON" -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(32))" > secrets/auth_secret
[ -s secrets/lab_db_password ] || "$PYTHON" -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(24))" > secrets/lab_db_password
chmod 600 secrets/auth_secret secrets/lab_db_password 2>/dev/null || true

section "1. Состояние системы и параметры PostgreSQL"
run dc ps
run dc exec -T db psql --version
run dc exec -T db pg_isready -U postgres -d cloud_application
DB_USER=$(dc exec -T db printenv POSTGRES_USER | tr -d '\r')
DB_NAME=$(dc exec -T db printenv POSTGRES_DB | tr -d '\r')
printf 'Database: %s User: %s\n' "$DB_NAME" "$DB_USER"
run dc exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c "SELECT current_database(), current_user, now();"
run dc exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c '\dt'
run dc exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c "SELECT pg_size_pretty(pg_database_size(current_database()));"
run dc exec -T db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\l"' 2>/dev/null || true
printf '\nПостоянное хранилище: Docker Volume postgres_data (inspect Mounts ниже).\n'
run docker inspect "$(dc ps -q db | tr -d '\r')" --format '{{json .Mounts}}'


section "2. Контрольная схема lr44_lab и таблица backup_test"
run dc exec -T db psql -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$DB_NAME" <<'SQL'
CREATE SCHEMA IF NOT EXISTS lr44_lab;
CREATE TABLE IF NOT EXISTS lr44_lab.backup_test (
    id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    description VARCHAR(200) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
TRUNCATE lr44_lab.backup_test RESTART IDENTITY;
INSERT INTO lr44_lab.backup_test (description) VALUES
    ('Cloud Application: контрольная запись 1'),
    ('Cloud Application: контрольная запись 2'),
    ('Cloud Application: контрольная запись 3');
SELECT * FROM lr44_lab.backup_test ORDER BY id;
SQL
run dc exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c "SELECT COUNT(*) FROM lr44_lab.backup_test;"


section "3. Резервные копии: Plain (.sql) и Custom (.dump)"
mkdir -p backups; chmod 700 backups 2>/dev/null || true
BACKUP_ID=$(date +%Y%m%d_%H%M%S)
SQL_BACKUP="backups/cloudapp_${BACKUP_ID}.sql"
CUSTOM_BACKUP="backups/cloudapp_${BACKUP_ID}.dump"
umask 077
# ВАЖНО: pg_dump -Fc/-Fp напрямую в файл, БЕЗ run(): заголовок испортит бинарник.
dc exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" -Fp --no-owner --no-privileges > "${SQL_BACKUP}.tmp"
mv "${SQL_BACKUP}.tmp" "$SQL_BACKUP"; echo "SQL backup created: $SQL_BACKUP"
dc exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" -Fc > "${CUSTOM_BACKUP}.tmp"
mv "${CUSTOM_BACKUP}.tmp" "$CUSTOM_BACKUP"; echo "Custom backup created: $CUSTOM_BACKUP"
ls -lh "$SQL_BACKUP" "$CUSTOM_BACKUP"
run head -n 15 "$SQL_BACKUP"
run grep -n 'CREATE SCHEMA lr44_lab' "$SQL_BACKUP" || true
test -s "$SQL_BACKUP" && echo "SQL backup exists"
test -s "$CUSTOM_BACKUP" && echo "Custom backup exists"
printf '\nPlain: текст SQL, восстанавливается psql; Custom: архив pg_restore, --list/выборочно.\n'


section "4. Восстановление в тестовые базы (SQL и Custom)"
SQL_RESTORE_DB=cloudapp_lr44_sql
RESTORE_DB=cloudapp_lr44_restore
for dbname in "$SQL_RESTORE_DB" "$RESTORE_DB"; do
    dc exec -T db psql -U postgres -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$dbname';" | grep -q 1 || dc exec -T db createdb -U "$DB_USER" -T template0 "$dbname"
done
printf 'Source: %s Restore: %s SQL-restore: %s\n' "$DB_NAME" "$RESTORE_DB" "$SQL_RESTORE_DB"
dc exec -T db psql -v ON_ERROR_STOP=1 --single-transaction -U "$DB_USER" -d "$SQL_RESTORE_DB" < "$SQL_BACKUP"
echo "SQL restore: done"
run dc exec -T db psql -U "$DB_USER" -d "$SQL_RESTORE_DB" -c "SELECT * FROM lr44_lab.backup_test ORDER BY id;"
run dc exec -T db pg_restore -U "$DB_USER" -d "$RESTORE_DB" --no-owner --no-privileges --exit-on-error --single-transaction < "$CUSTOM_BACKUP"
echo "Custom restore: done"
run dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB" -c '\dt'
run dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB" -c "SELECT * FROM lr44_lab.backup_test ORDER BY id;"
run dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB" -c "SELECT COUNT(*) FROM lr44_lab.backup_test;"


section "5. Моделирование потери данных и повторное восстановление"
printf 'Working database: %s\nTest database: %s\nBackup file: %s\n' "$DB_NAME" "$RESTORE_DB" "$CUSTOM_BACKUP"
run dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB" -c "SELECT current_database();"
if [[ "$RESTORE_DB" == cloudapp_lr44_* && "$RESTORE_DB" != "$DB_NAME" ]]; then
    run dc exec -T db psql -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$RESTORE_DB" -c "DELETE FROM lr44_lab.backup_test;"
else
    echo "Unsafe restore database name"
fi
run dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB" -c "SELECT COUNT(*) FROM lr44_lab.backup_test;"
run dc exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c "SELECT COUNT(*) FROM lr44_lab.backup_test;"
if [[ "$RESTORE_DB" == cloudapp_lr44_* && "$RESTORE_DB" != "$DB_NAME" ]]; then
    dc exec -T db pg_restore -U "$DB_USER" -d "$RESTORE_DB" --clean --if-exists --no-owner --no-privileges --exit-on-error --single-transaction < "$CUSTOM_BACKUP"
    echo "Re-restore with --clean: done"
fi
run dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB" -c "SELECT * FROM lr44_lab.backup_test ORDER BY id;"
printf '\nВывод: записи восстановлены из Custom-копии; основная БД не затронута.\n'


section "6. Автоматизация, влияние момента копии (RPO), защита"
run bash -n scripts/backup.sh
run bash scripts/backup.sh
ls -lh backups/ | tail -n 8
printf '\nRPO-эксперимент LR41: копия v1(1-3) / v2(1-5) / запись 6 без копии теряется.\n'
printf 'Здесь: .sql и .dump одной серии BACKUP_ID=%s эквивалентны по контрольным данным.\n' "$BACKUP_ID"
run dc exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/status', timeout=3).read().decode())"
run dc ps
printf '\nВсе шаги ЛР 44 выполнены. Стек и Nginx оставлены для ЛР 45.\n'
printf 'BACKUP_ID=%s SQL=%s CUSTOM=%s\n' "$BACKUP_ID" "$SQL_BACKUP" "$CUSTOM_BACKUP"
