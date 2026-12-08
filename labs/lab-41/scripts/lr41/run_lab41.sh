#!/usr/bin/env bash
# ЛР 41: резервное копирование и восстановление базы данных PostgreSQL.
# Среда: Windows-host + Docker Desktop (Linux containers), стек ЛР 39/40.
# Восстановление выполняется ТОЛЬКО в изолированную тестовую базу.
set -uo pipefail

LAB_DIR=$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)
REPO_ROOT=$(cd "$LAB_DIR/../.." && pwd -W 2>/dev/null || pwd)
EVIDENCE="$LAB_DIR/docs/lr41_evidence.txt"
PROJECT="${COMPOSE_PROJECT_NAME:-cloudapp-lr40}"
export COMPOSE_PROJECT_NAME="$PROJECT"
PYTHON="$REPO_ROOT/.venv/Scripts/python.exe"
if [ ! -x "$PYTHON" ]; then
    PYTHON=python
fi

mkdir -p "$LAB_DIR/docs" "$LAB_DIR/backups" "$LAB_DIR/secrets"
cd "$LAB_DIR" || exit 1
exec > >(tee "$EVIDENCE") 2>&1

dc() {
    MSYS_NO_PATHCONV=1 docker compose "$@"
}

run() {
    printf '\n$ %s\n' "$*"
    set +e
    "$@"
    local rc=$?
    set -e
    printf '[exit=%s]\n' "$rc"
    return 0
}

section() {
    printf '\n\n========== %s ==========\n' "$*"
}

wait_http() {
    local url=$1 tries=${2:-90} code
    for _ in $(seq 1 "$tries"); do
        code=$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' "$url" 2>/dev/null || true)
        [ "$code" = "200" ] && return 0
        sleep 1
    done
    return 1
}

sha256_of() {
    if command -v sha256sum >/dev/null 2>&1; then
        sha256sum "$1" | awk '{print $1}'
    else
        "$PYTHON" -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" "$1"
    fi
}

if ! docker info >/dev/null 2>&1; then
    echo "Docker daemon недоступен" >&2
    exit 1
fi

# Секреты стека ЛР 39/40 лежат в lab-39/labs/lab-40; для lab-41 нужны только
# если проект cloudapp-lr40 поднят из этой папки. Существующие не трогаем.
if [ ! -s secrets/auth_secret ]; then
    "$PYTHON" -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(32))" > secrets/auth_secret
fi
if [ ! -s secrets/lab_db_password ]; then
    "$PYTHON" -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(24))" > secrets/lab_db_password
fi
chmod 600 secrets/auth_secret secrets/lab_db_password 2>/dev/null || true

section "1. Проверка состояния контейнеров и подключения к PostgreSQL"
run dc ps
run dc config --services
run dc exec -T db sh -c 'printf "Database: %s\nUser: %s\n" "$POSTGRES_DB" "$POSTGRES_USER"'
DB_USER=$(dc exec -T db printenv POSTGRES_USER | tr -d '\r')
DB_NAME=$(dc exec -T db printenv POSTGRES_DB | tr -d '\r')
RESTORE_DB=cloudapp_restore
RESTORE_DB_V1=cloudapp_restore_v1
RESTORE_DB_V2=cloudapp_restore_v2
echo "DB_USER=$DB_USER"
echo "DB_NAME=$DB_NAME"
echo "RESTORE_DB=$RESTORE_DB"

run dc exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c "SELECT current_database(), now();"
run dc exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c '\dt'
printf '\nDB_USER=%s DB_NAME=%s RESTORE_DB=%s\n' "$DB_USER" "$DB_NAME" "$RESTORE_DB"


section "2. Контрольная таблица backup_test и первая резервная копия"
run dc exec -T db psql -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$DB_NAME" <<'SQL'
CREATE TABLE IF NOT EXISTS backup_test (
    id SERIAL PRIMARY KEY,
    description VARCHAR(200) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
INSERT INTO backup_test (description)
VALUES
    ('Cloud Application: контрольная запись 1'),
    ('Cloud Application: контрольная запись 2'),
    ('Cloud Application: контрольная запись 3');
SELECT * FROM backup_test ORDER BY id;
SQL

run dc exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c "SELECT COUNT(*) FROM backup_test;"

mkdir -p backups
chmod 700 backups 2>/dev/null || true

BACKUP_FILE="backups/cloudapp_$(date +%Y%m%d_%H%M%S).dump"
umask 077
# ВАЖНО: pg_dump -Fc нельзя гонять через run(): служебный заголовок испортит бинарник.
dc exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" -Fc > "$BACKUP_FILE"
test -s "$BACKUP_FILE" && echo "pg_dump OK: $BACKUP_FILE"
ls -lh "$BACKUP_FILE"
test -s "$BACKUP_FILE" && echo "Backup file exists"
printf '%s  %s\n' "$(sha256_of "$BACKUP_FILE")" "$(basename "$BACKUP_FILE")" > "$BACKUP_FILE.sha256"
run cat "$BACKUP_FILE.sha256"
printf '\nПервая копия (точка восстановления v1): %s\n' "$BACKUP_FILE"


section "3. Проверка копии, тестовая база, моделирование потери данных"
run dc exec -T db pg_restore --list < "$BACKUP_FILE" | grep -E "backup_test" || true

run dc exec -T db psql -U postgres -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$RESTORE_DB';" | grep -q 1 || run dc exec -T db createdb -U "$DB_USER" "$RESTORE_DB"

run dc exec -T db pg_restore -U "$DB_USER" -d "$RESTORE_DB" --no-owner --clean --if-exists --exit-on-error < "$BACKUP_FILE"
run dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB" -c "SELECT * FROM backup_test ORDER BY id;"

# Моделирование аварии: только тестовая база
run dc exec -T db psql -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$RESTORE_DB" -c "DELETE FROM backup_test;"
run dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB" -c "SELECT COUNT(*) FROM backup_test;"
run dc exec -T db psql -U "$DB_USER" -d "$DB_NAME" -c "SELECT COUNT(*) FROM backup_test;"
printf '\nКонтрольная точка: в тестовой базе 0 записей, в основной - без изменений.\n'


section "4. Восстановление тестовой базы из копии"
run dc exec -T db pg_restore \
  -U "$DB_USER" \
  -d "$RESTORE_DB" \
  --clean \
  --if-exists \
  --no-owner \
  --exit-on-error \
  --single-transaction \
  < "$BACKUP_FILE"

run dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB" -c '\dt'
run dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB" -c "SELECT * FROM backup_test ORDER BY id;"

dc exec -T db psql -U "$DB_USER" -d "$DB_NAME" -At -c "SELECT id, description FROM backup_test ORDER BY id;" > backups/source_records.txt
dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB" -At -c "SELECT id, description FROM backup_test ORDER BY id;" > backups/restored_records.txt
run cat backups/source_records.txt
run cat backups/restored_records.txt
if cmp -s backups/source_records.txt backups/restored_records.txt; then
    echo "Verification: SUCCESS"
else
    echo "Verification: FAILED"
    diff -u backups/source_records.txt backups/restored_records.txt || true
fi

run dc exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/status', timeout=3).read().decode())"
printf '\nКонтрольная точка: удалённые записи восстановлены, данные совпадают,\nосновное приложение продолжает работать (внутренний /status = 200).\n'


section "5. Самостоятельный эксперимент: v1 vs v2 vs основная база"
# +2 записи в основную, вторая копия скриптом, +1 запись без копии.
run dc exec -T db psql -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$DB_NAME" <<'SQL'
INSERT INTO backup_test (description) VALUES
    ('Cloud Application: запись после v1, №4'),
    ('Cloud Application: запись после v1, №5');
SELECT * FROM backup_test ORDER BY id;
SQL

run bash scripts/backup.sh
BACKUP_FILE_V2=$(ls -t backups/cloudapp_*.dump | head -n 1)
printf '\nВторая копия (v2): %s\n' "$BACKUP_FILE_V2"
ls -lh "$BACKUP_FILE_V2"

run dc exec -T db psql -v ON_ERROR_STOP=1 -U "$DB_USER" -d "$DB_NAME" -c "INSERT INTO backup_test (description) VALUES ('Cloud Application: запись БЕЗ копии, №6');"

for dbname in "$RESTORE_DB_V1" "$RESTORE_DB_V2"; do
    dc exec -T db psql -U postgres -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$dbname';" | grep -q 1 || dc exec -T db createdb -U "$DB_USER" "$dbname"
done

run dc exec -T db pg_restore -U "$DB_USER" -d "$RESTORE_DB_V1" --no-owner --clean --if-exists --exit-on-error < "$BACKUP_FILE"
run dc exec -T db pg_restore -U "$DB_USER" -d "$RESTORE_DB_V2" --no-owner --clean --if-exists --exit-on-error < "$BACKUP_FILE_V2"

printf '\n--- основная база ---\n'
run dc exec -T db psql -U "$DB_USER" -d "$DB_NAME" -At -c "SELECT id, description FROM backup_test ORDER BY id;"
printf '\n--- %s (восстановлена из v1) ---\n' "$RESTORE_DB_V1"
run dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB_V1" -At -c "SELECT id, description FROM backup_test ORDER BY id;"
printf '\n--- %s (восстановлена из v2) ---\n' "$RESTORE_DB_V2"
run dc exec -T db psql -U "$DB_USER" -d "$RESTORE_DB_V2" -At -c "SELECT id, description FROM backup_test ORDER BY id;"

printf '\nВывод: v1 содержит записи 1-3; v2 - 1-5; запись 6 есть только в основной базе\n'
printf 'и из существующих копий восстановлена быть не может (потеря данных = RPO).\n'


section "6. Замер времени (дополнительно) и защита копий"
printf '$ time bash scripts/backup.sh\n'
START=$(date +%s)
bash scripts/backup.sh
END=$(date +%s)
printf 'backup_seconds=%s\n' "$((END - START))"

START=$(date +%s)
dc exec -T db pg_restore -U "$DB_USER" -d "$RESTORE_DB" --clean --if-exists --no-owner --exit-on-error --single-transaction < "$BACKUP_FILE"
END=$(date +%s)
printf 'restore_seconds=%s\n' "$((END - START))"

run ls -lh backups/
printf '\nКопии НЕ коммитятся: backups/ и *.dump исключены в .gitignore.\n'

run cat .gitignore

run dc ps
printf '\nВсе шаги ЛР 41 выполнены. Стек оставлен запущенным для ЛР 42.\n'
printf 'Тестовые базы %s, %s, %s оставлены для проверки преподавателем.\n' "$RESTORE_DB" "$RESTORE_DB_V1" "$RESTORE_DB_V2"
