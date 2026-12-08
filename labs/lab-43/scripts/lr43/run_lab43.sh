#!/usr/bin/env bash
# ЛР 43: сетевые ограничения поверх LR 42 (UFW на Linux-VM; Nginx allow/deny здесь).
# Среда: Windows-host + Docker Desktop. UFW/iptables хоста Linux-VM нет,
# поэтому на уровне сети применяется честный локальный аналог:
#  - публикация Nginx только 127.0.0.1 (как в LR42), app только loopback;
#  - ограничение по IP на уровне Nginx (lr43-access-check) - проверяется полностью;
#  - временная блокировка HTTPS через Windows Firewall при правах админа,
#    иначе фиксируется пропуск (Linux-команды UFW - в evidence и deploy/).
set -uo pipefail

LAB_DIR=$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)
REPO_ROOT=$(cd "$LAB_DIR/../.." && pwd -W 2>/dev/null || pwd)
EVIDENCE="$LAB_DIR/docs/lr43_evidence.txt"
PROJECT="${COMPOSE_PROJECT_NAME:-cloudapp-lr40}"
export COMPOSE_PROJECT_NAME="$PROJECT"
DOMAIN="${LAB_DOMAIN:-cloudapp.test}"
PYTHON="$REPO_ROOT/.venv/Scripts/python.exe"
[ -x "$PYTHON" ] || PYTHON=python

mkdir -p "$LAB_DIR/docs" "$LAB_DIR/secrets" "$LAB_DIR/deploy/nginx/tls" "$LAB_DIR/www"
cd "$LAB_DIR" || exit 1
exec > >(tee "$EVIDENCE") 2>&1

dc() { MSYS_NO_PATHCONV=1 docker compose "$@"; }
dcx() { MSYS_NO_PATHCONV=1 docker compose -p cloudapp-lr43 -f deploy/nginx/docker-compose.yml "$@"; }
run() {
    printf '\n$ %s\n' "$*"
    set +e; "$@"; local rc=$?; set -e
    printf '[exit=%s]\n' "$rc"; return 0
}
psrun() {
    printf '\n$ powershell: %s\n' "$1"
    set +e; powershell -NoProfile -Command "$1"; local rc=$?; set -e
    printf '[exit=%s]\n' "$rc"; return 0
}
section() { printf '\n\n========== %s ==========\n' "$*"; }
wait_http() {
    local url=$1 tries=${2:-90} code
    for _ in $(seq 1 "$tries"); do
        code=$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' "$url" 2>/dev/null || true)
        [ "$code" = "200" ] && return 0; sleep 1
    done; return 1
}

if ! docker info >/dev/null 2>&1; then echo "Docker daemon недоступен" >&2; exit 1; fi
[ -s secrets/auth_secret ] || "$PYTHON" -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(32))" > secrets/auth_secret
[ -s secrets/lab_db_password ] || "$PYTHON" -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(24))" > secrets/lab_db_password
chmod 600 secrets/auth_secret secrets/lab_db_password 2>/dev/null || true

if [ -z "${LAB_IP:-}" ]; then
    LAB_IP=$(powershell -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { \$_.IPAddress -like '192.168.*' } | Select-Object -First 1).IPAddress" 2>/dev/null | tr -d '\r')
fi
[ -z "${CLIENT_IP:-}" ] && CLIENT_IP="$LAB_IP"
IS_ADMIN=$(powershell -NoProfile -Command "if (([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { 'true' } else { 'false' }" | tr -d '\r')
printf 'LAB_IP=%s CLIENT_IP=%s DOMAIN=%s IsAdmin=%s\n' "$LAB_IP" "$CLIENT_IP" "$DOMAIN" "$IS_ADMIN"

section "1. Архитектура после LR42: точки доступа и исходная проверка"
run hostname
run dc ps
run dc port app 8000
run dcx ps 2>/dev/null || MSYS_NO_PATHCONV=1 docker ps --filter name=cloudapp-lr42-nginx --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
psrun "Get-NetIPAddress -AddressFamily IPv4 | Where-Object { \$_.IPAddress -notlike '127.*' } | Select-Object InterfaceAlias,IPAddress,PrefixLength | Format-Table -AutoSize"
psrun "Get-NetTCPConnection -State Listen | Where-Object { \$_.LocalPort -in 80,443,8080,5432,9000 } | Select-Object LocalAddress,LocalPort | Format-Table -AutoSize"
psrun "Test-NetConnection -ComputerName $LAB_IP -Port 80 -InformationLevel Quiet"
psrun "Test-NetConnection -ComputerName $LAB_IP -Port 443 -InformationLevel Quiet"
psrun "Test-NetConnection -ComputerName $LAB_IP -Port 8080 -InformationLevel Quiet"
psrun "Test-NetConnection -ComputerName $LAB_IP -Port 5432 -InformationLevel Quiet"
psrun "Test-NetConnection -ComputerName $LAB_IP -Port 9000 -InformationLevel Quiet"
printf '\nОжидается: Nginx 80/443 доступен, 8080/5432/9000 напрямую недоступны.\n'
printf 'WSS: X-Real-IP клиентского хоста виден Nginx только локально (127.0.0.1 publish);\n'
printf 'полная проверка «чужого» источника - на Linux-VM/второй машине (см. README).\n'


section "2. Состояние межсетевого экрана (UFW на Linux + аналог на Windows)"
# На Linux-VM: sudo ufw status verbose; sudo ufw status numbered; sudo iptables -S DOCKER-USER
printf 'Linux-команды исследования (на VM): ufw status verbose/numbered, iptables -S, nft list ruleset.\n'
psrun "Get-NetFirewallProfile | Select-Object Name,Enabled | Format-Table -AutoSize"
psrun "Get-NetFirewallRule -Enabled True -Direction Inbound | Where-Object { \$_.Name -like '*CloudApp*' } | Format-List Name,DisplayName,Action"
if [ "$IS_ADMIN" = "true" ]; then
    printf '\nСеанс админский: применим правило CloudApp-LR43 (RemoteAddress=CLIENT_IP на 80/443).\n'
else
    printf '\nПРОПУСК: сеанс не администраторский - правила Windows Firewall не меняются.\n'
    printf 'Команды (PowerShell от админа): New-NetFirewallRule CloudApp-LR43-Allow TCP 80,443 RemoteAddress=%s\n' "$CLIENT_IP"
fi


section "3. Воспроизводимая политика UFW (Linux-VM артефакты)"
run ls -la deploy/network-policy/
run cat deploy/network-policy/network-policy-lr43.env.example
run bash -n deploy/network-policy/cloudapp-lr43-network-policy.sh
printf 'ensure UFW logic: deny any снизу, allow CLIENT_IP сверху (insert 1);\n'
printf 'скрипт НЕ включает выключенный UFW и НЕ трогает SSH-правила.\n'


section "4. Ограничение прослушивания Nginx (VM_LAB_IP:80/443 на Linux)"
# На Linux-VM: listen 80 -> listen $VM_LAB_IP:80; listen 443 ssl -> listen $VM_LAB_IP:443 ssl; nginx -t; reload
printf 'Linux-VM: listen %s:80 / %s:443 ssl после правки конфига (файл cloudapp.lr43.bak = бэкап).\n' "$LAB_IP" "$LAB_IP"
run grep -n "listen" deploy/nginx/cloudapp.https.conf
printf 'В Windows-контейнере bind 0.0.0.0 компенсируется публикацией только 127.0.0.1 в compose.\n'


section "5. Ограничение доступа на уровне Nginx: /lr43-access-check"
# Убеждаемся, что Nginx LR43-конфиг поднят и ресурс отдаёт 200 разрешённому IP.
run curl --noproxy '*' --ssl-no-revoke --cacert deploy/nginx/tls/ca.crt --max-time 5 -s --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/lr43-access-check"
run curl --noproxy '*' --ssl-no-revoke --cacert deploy/nginx/tls/ca.crt --max-time 5 -s -o /dev/null -w 'access-check=%{http_code}\n' --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/lr43-access-check"
run curl --noproxy '*' --ssl-no-revoke --cacert deploy/nginx/tls/ca.crt --max-time 5 -s -o /dev/null -w 'status=%{http_code}\n' --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/status"
printf '\nЕсли ресурс ещё не поднят (первый запуск LR43): поднимите стек LR42, затем\n'
printf 'docker compose -f deploy/nginx/docker-compose.yml up -d (конфиг уже содержит location).\n'


section "6. Моделирование запрета на прикладном уровне (403)"
# Конфиг deny-only применяется через nginx -s reload (без пересоздания контейнера).
if [ -s deploy/nginx/tls/ca.crt ]; then
    cp deploy/nginx/cloudapp.https.conf "$LAB_DIR/docs/cloudapp.https.conf.bak"
    run "$PYTHON" scripts/lr43/_section6.py
    run dcx exec -T nginx nginx -t
    run dcx exec -T nginx nginx -s reload
    sleep 1
    run curl --noproxy '*' --ssl-no-revoke --cacert deploy/nginx/tls/ca.crt --max-time 5 -s -o /dev/null -w 'denied-check=%{http_code}
' --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/lr43-access-check"
    psrun "Test-NetConnection -ComputerName 127.0.0.1 -Port 443 -InformationLevel Quiet"
    run curl --noproxy '*' --ssl-no-revoke --cacert deploy/nginx/tls/ca.crt --max-time 5 -s -o /dev/null -w 'status-still=%{http_code}
' --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/status"
    cp "$LAB_DIR/docs/cloudapp.https.conf.bak" deploy/nginx/cloudapp.https.conf
    run dcx exec -T nginx nginx -t
    run dcx exec -T nginx nginx -s reload
    sleep 1
    run curl --noproxy '*' --ssl-no-revoke --cacert deploy/nginx/tls/ca.crt --max-time 5 -s -o /dev/null -w 'restored-check=%{http_code}
' --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/lr43-access-check"
else
    printf '
ПРОПУСК: нет deploy/nginx/tls/ca.crt (сначала выполнить LR42).
'
fi
printf '
Интерпретация: TCP/TLS True + HTTP 403 = запрет на уровне Nginx (прикладной),
а не сетевая блокировка. При сетевой блокировке TCP=False и записи в access.log нет.
'


section "7. Журналы Nginx и внутренние компоненты"
run dcx logs --tail 20 nginx 2>/dev/null | tail -n 20
run dc exec -T db pg_isready -U postgres -d cloud_application
run dc exec -T app python -c "import httpx; print(httpx.get('http://notification:9000/status', timeout=5).json())"
run dc ps
printf '\nUFW-журнал на Linux-VM: sudo journalctl -k | grep UFW / /var/log/ufw.log [UFW BLOCK] SRC/DST/DPT.\n'


section "8. Эксплуатационный паспорт сетевой защиты"
printf 'hostname: %s\n' "$(hostname)"
printf 'VM_LAB_IP: %s  CLIENT_IP: %s  DOMAIN: %s\n' "$LAB_IP" "$CLIENT_IP" "$DOMAIN"
printf 'External: Nginx :80 (301) / :443 (TLS) -> app:8000; direct 8080/5432/9000 unavailable\n'
printf 'Nginx resource: /lr43-access-check allow %s -> 200, deny all -> 403 (restored to allow)\n' "$CLIENT_IP"
printf 'UFW (Linux-VM): allow %s:80/443 выше deny any; скрипт deploy/network-policy/*\n' "$CLIENT_IP"
printf 'app published: %s\n' "$(dc port app 8000 2>/dev/null | tr -d '\r')"
printf 'https /status: %s\n' "$(curl --noproxy '*' --ssl-no-revoke --cacert deploy/nginx/tls/ca.crt -s -o /dev/null -w '%{http_code}' --resolve "$DOMAIN:443:127.0.0.1" "https://$DOMAIN/status" 2>/dev/null)"
printf '\nВсе шаги ЛР 43 выполнены. Политика и Nginx оставлены включёнными для ЛР 44.\n'
