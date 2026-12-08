#!/usr/bin/env bash
# ЛР 42: reverse proxy Nginx + HTTPS (учебный CA, редирект 80 -> 443).
# Среда: Windows-host + Docker Desktop. Nginx на Linux-host здесь нет,
# поэтому прокси поднимается отдельным контейнером (deploy/nginx/*),
# а порт приложения перепубликуется только на 127.0.0.1:8080.
# На Linux-VM эквивалент: конфиги deploy/nginx/cloudapp.*.conf ставятся
# в /etc/nginx/sites-available/, сертификаты - в /etc/nginx/tls/cloudapp/.
set -uo pipefail

LAB_DIR=$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)
REPO_ROOT=$(cd "$LAB_DIR/../.." && pwd -W 2>/dev/null || pwd)
EVIDENCE="$LAB_DIR/docs/lr42_evidence.txt"
PROJECT="${COMPOSE_PROJECT_NAME:-cloudapp-lr40}"
export COMPOSE_PROJECT_NAME="$PROJECT"
DOMAIN="${LAB_DOMAIN:-cloudapp.test}"
PYTHON="$REPO_ROOT/.venv/Scripts/python.exe"
if [ ! -x "$PYTHON" ]; then
    PYTHON=python
fi

mkdir -p "$LAB_DIR/docs" "$LAB_DIR/secrets" "$LAB_DIR/deploy/nginx/tls"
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

psrun() {
    printf '\n$ powershell: %s\n' "$1"
    set +e
    powershell -NoProfile -Command "$1"
    local rc=$?
    set -e
    printf '[exit=%s]\n' "$rc"
    return 0
}

section() {
    printf '\n\n========== %s ==========\n' "$*"
}

# Git Bash превращает /tls/... в C:/Program Files/Git/tls/... - используем
# пути без ведущего слэша: относительные от cwd tls/ или абсолютные вида C:/...
TLS_HOST_DIR="$LAB_DIR/deploy/nginx/tls"
WIN_TLS=$(echo "$TLS_HOST_DIR" | sed 's|^/c/|C:/|')
openssl_local() {
    MSYS_NO_PATHCONV=1 openssl "$@"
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

if ! docker info >/dev/null 2>&1; then
    echo "Docker daemon недоступен" >&2
    exit 1
fi

if [ ! -s secrets/auth_secret ]; then
    "$PYTHON" -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(32))" > secrets/auth_secret
fi
if [ ! -s secrets/lab_db_password ]; then
    "$PYTHON" -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(24))" > secrets/lab_db_password
fi
chmod 600 secrets/auth_secret secrets/lab_db_password 2>/dev/null || true

# LAB_IP - предпочтительно 192.168.* (как в ЛР 39/40)
if [ -z "${LAB_IP:-}" ]; then
    LAB_IP=$(powershell -NoProfile -Command \
        "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { \$_.IPAddress -like '192.168.*' } | Select-Object -First 1).IPAddress" \
        2>/dev/null | tr -d '\r')
fi
printf 'LAB_IP=%s\nDOMAIN=%s\n' "$LAB_IP" "$DOMAIN"


section "1. Исходная архитектура: прямой опубликованный порт приложения"
run dc ps
run dc port app 8000
run curl --noproxy '*' --max-time 5 -s -o /dev/null -w 'direct status=%{http_code}\n' "http://$LAB_IP:8080/status"
psrun "Get-NetTCPConnection -State Listen -LocalPort 8080 -ErrorAction SilentlyContinue | Select-Object LocalAddress,LocalPort | Format-Table -AutoSize"
printf '\nДо ЛР 42 внешний клиент может обратиться напрямую к app:8080.\n'


section "2. Исключение прямого доступа: app только на loopback"
printf 'APP_PUBLISH_IP=127.0.0.1\n' > .env
run cat .env
run dc config --quiet
run dc up -d --no-deps --force-recreate app
wait_http http://127.0.0.1:8080/status 90
run dc ps
run dc port app 8000
psrun "Get-NetTCPConnection -State Listen -LocalPort 8080 -ErrorAction SilentlyContinue | Select-Object LocalAddress,LocalPort | Format-Table -AutoSize"
psrun "Test-NetConnection -ComputerName $LAB_IP -Port 8080 -InformationLevel Quiet"
run curl --noproxy '*' --max-time 3 -sS "http://$LAB_IP:8080/status"
printf '\nОжидается: по сетевому адресу порт недоступен, по loopback - 200.\n'


section "3. Учебный центр сертификации и серверный сертификат"
TLS_DIR="$LAB_DIR/deploy/nginx/tls"
mkdir -p "$TLS_DIR"
if [ ! -s "$TLS_DIR/ca.key" ]; then
    openssl_local genrsa -out "$WIN_TLS/ca.key" 3072
    chmod 600 "$TLS_DIR/ca.key" 2>/dev/null || true
fi
if [ ! -s "$TLS_DIR/ca.crt" ]; then
    openssl_local req -x509 -new -key "$WIN_TLS/ca.key" -sha256 -days 365 \
        -out "$WIN_TLS/ca.crt" -subj "/CN=Cloud Application Lab CA" \
        -addext "basicConstraints=critical,CA:TRUE" \
        -addext "keyUsage=critical,keyCertSign,cRLSign"
fi
run openssl_local x509 -in "$WIN_TLS/ca.crt" -noout -subject -issuer -dates

if [ ! -s "$TLS_DIR/cloudapp.key" ]; then
    openssl_local genrsa -out "$WIN_TLS/cloudapp.key" 2048
    chmod 600 "$TLS_DIR/cloudapp.key" 2>/dev/null || true
fi
openssl_local req -new -key "$WIN_TLS/cloudapp.key" -out "$WIN_TLS/cloudapp.csr" -subj "/CN=$DOMAIN"
cat > "$TLS_DIR/cloudapp.ext" <<'EOF'
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth
subjectAltName = @alt_names
[alt_names]
DNS.1 = cloudapp.test
EOF
openssl_local x509 -req -in "$WIN_TLS/cloudapp.csr" \
    -CA "$WIN_TLS/ca.crt" -CAkey "$WIN_TLS/ca.key" -CAcreateserial \
    -out "$WIN_TLS/cloudapp.crt" -days 90 -sha256 -extfile "$WIN_TLS/cloudapp.ext"
run openssl_local x509 -in "$WIN_TLS/cloudapp.crt" -noout -subject -issuer -dates -ext subjectAltName
run openssl_local verify -CAfile "$WIN_TLS/ca.crt" "$WIN_TLS/cloudapp.crt"
printf '\nОжидается: subject=CN=%s, SAN DNS:%s, verify OK.\n' "$DOMAIN" "$DOMAIN"


section "4. Запуск обратного прокси Nginx (контейнер)"
run dc -f deploy/nginx/docker-compose.yml config --quiet
run dc -f deploy/nginx/docker-compose.yml up -d
for _ in $(seq 1 30); do
    curl --noproxy '*' -s -o /dev/null "http://127.0.0.1/status" -H "Host: $DOMAIN" && break || sleep 1
done
run dc -f deploy/nginx/docker-compose.yml ps
psrun "Get-NetTCPConnection -State Listen | Where-Object { \$_.LocalPort -in 80,443,8080 } | Select-Object LocalAddress,LocalPort | Format-Table -AutoSize"

# Проверка синтаксиса внутри контейнера
run dc -f deploy/nginx/docker-compose.yml exec -T nginx nginx -t


section "5. Проверки: редирект HTTP->HTTPS, HTTPS, прямой доступ закрыт"
printf '\n--- HTTP (ожидается 301 на HTTPS) ---\n'
run curl --noproxy '*' -s -o /dev/null -w '%{http_code}\n' -H "Host: $DOMAIN" http://127.0.0.1/status
run curl --noproxy '*' --max-time 5 -I -H "Host: $DOMAIN" http://127.0.0.1/status

printf '\n--- HTTPS с проверкой по учебному CA ---\n'
run curl --noproxy '*' --ssl-no-revoke --cacert "$TLS_DIR/ca.crt" --max-time 5 -s -o /dev/null -w 'https status=%{http_code}\n' --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/status"
run curl --noproxy '*' --ssl-no-revoke --cacert "$TLS_DIR/ca.crt" --max-time 5 -i --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/status" | head -n 12
run curl --noproxy '*' --ssl-no-revoke --cacert "$TLS_DIR/ca.crt" --max-time 5 -s -o /dev/null -w 'https docs=%{http_code}\n' --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/docs"

printf '\n--- Прямой внешний доступ к 8080 (ожидается недоступен) ---\n'
psrun "Test-NetConnection -ComputerName $LAB_IP -Port 8080 -InformationLevel Quiet"

printf '\n--- Внутренние взаимодействия (без изменений) ---\n'
run dc exec -T app python -c "import httpx; print(httpx.get('http://notification:9000/status', timeout=5).json())"
run dc exec -T db pg_isready -U postgres -d cloud_application


section "6. Оператору: hosts и доверие CA на клиентской машине"
printf '\nНа Windows-клиенте (от администратора) добавить в hosts:\n'
printf '  %s %s\n' "$LAB_IP" "$DOMAIN"
printf 'и импортировать CA в доверенные (PowerShell от администратора):\n'
printf '  Import-Certificate -FilePath deploy\\nginx\\tls\\ca.crt -CertStoreLocation Cert:\\LocalMachine\\Root\n'
printf '\nПосле этого: https://%s/status и https://%s/docs - без предупреждений.\n' "$DOMAIN" "$DOMAIN"
printf '\nОстановка прокси: docker compose -f deploy/nginx/docker-compose.yml down\n'


section "7. Эксплуатационный паспорт"
printf 'hostname: %s\n' "$(hostname)"
printf 'LAB_IP: %s\n' "$LAB_IP"
printf 'DOMAIN: %s\n' "$DOMAIN"
printf 'Nginx: container cloudapp-lr42-nginx (127.0.0.1:80, 127.0.0.1:443; Linux-VM: host nginx+systemd)\n'
printf 'app published: %s\n' "$(dc port app 8000 | tr -d '\r')"
printf 'TLS: deploy/nginx/tls/cloudapp.crt (CA: deploy/nginx/tls/ca.crt, SAN=%s)\n' "$DOMAIN"
printf 'https /status: %s\n' "$(curl --noproxy '*' --ssl-no-revoke --cacert "$TLS_DIR/ca.crt" -s -o /dev/null -w '%{http_code}' --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/status")"
printf 'direct 8080 by LAB_IP: %s\n' "$(powershell -NoProfile -Command "(Test-NetConnection -ComputerName $LAB_IP -Port 8080 -InformationLevel Quiet)" | tr -d '\r')"

printf '\nВсе шаги ЛР 42 выполнены. Nginx и Compose-система оставлены работающими.\n'
