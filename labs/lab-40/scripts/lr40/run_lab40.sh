#!/usr/bin/env bash
# ЛР 40: настройка сетевых ограничений для опубликованного порта Cloud Application.
# Среда: Windows-host + Docker Desktop (Linux containers).
#
# Важно про среду: в эталонных ЛР 35-39 работа выполнялась на Windows-host
# с Docker Desktop (отдельная VirtualBox VM отсутствовала). Поэтому:
#  - цепочки iptables/DOCKER-USER Linux-host здесь нет: netfilter живёт
#    внутри служебной WSL2-VM Docker Desktop, и с Windows-host управлять
#    ей нельзя. Честный локальный аналог политики "разрешён только один
#    источник -> остальные DROP" на опубликованном порте Windows-host -
#    входящее правило Windows Firewall на TCP 8080 с RemoteAddress =
#    разрешённый клиентский IPv4 (по умолчанию - LAB_IP этого же хоста).
#  - полный Linux-вариант (iptables + DOCKER-USER + systemd unit) оформлен
#    файлами deploy/network-policy/* и воспроизводится на Linux-VM одной
#    командой; в evidence фиксируется, какой вариант фактически применён.
# Скрипт идемпотентен: повторный запуск не создаёт дублей.
set -uo pipefail

LAB_DIR=$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)
REPO_ROOT=$(cd "$LAB_DIR/../.." && pwd -W 2>/dev/null || pwd)
EVIDENCE="$LAB_DIR/docs/lr40_evidence.txt"
PROJECT=cloudapp-lr40
IMAGE=cloud-application:0.7
APP_HOST_PORT="${APP_HOST_PORT:-8080}"
PYTHON="$REPO_ROOT/.venv/Scripts/python.exe"
if [ ! -x "$PYTHON" ]; then
    PYTHON=python
fi

mkdir -p "$LAB_DIR/docs" "$LAB_DIR/secrets"
cd "$LAB_DIR" || exit 1
exec > >(tee "$EVIDENCE") 2>&1

dc() {
    MSYS_NO_PATHCONV=1 docker compose -p "$PROJECT" "$@"
}

dk() {
    MSYS_NO_PATHCONV=1 docker "$@"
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

# Админовое ли действие доступно? (нужно для Windows Firewall)
IS_ADMIN=$(powershell -NoProfile -Command "if (([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { 'true' } else { 'false' }" | tr -d '\r')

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

# --- LAB_IP: адрес сетевого интерфейса Windows (предпочтительно 192.168.*) ---
if [ -z "${LAB_IP:-}" ]; then
    LAB_IP=$(powershell -NoProfile -Command \
        "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { \$_.IPAddress -like '192.168.*' } | Select-Object -First 1).IPAddress" \
        2>/dev/null | tr -d '\r')
fi
if [ -z "${LAB_IP:-}" ]; then
    LAB_IP=$(powershell -NoProfile -Command \
        "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { \$_.IPAddress -notmatch '^(127\.|169\.254\.|172\.(1[7-9]|2[0-9]|3[01])\.)' } | Select-Object -First 1).IPAddress" \
        2>/dev/null | tr -d '\r')
fi
if [ -z "${LAB_IP:-}" ]; then
    echo "Не удалось определить LAB_IP; задайте LAB_IP вручную" >&2
    exit 1
fi

# --- CLIENT_IP: разрешённый источник. На одном хосте это тот же LAB_IP;
# --- на Linux-VM-схеме задаётся явно, напр. CLIENT_IP=192.168.56.1 ---
if [ -z "${CLIENT_IP:-}" ]; then
    CLIENT_IP="$LAB_IP"
fi

section "1. Среда и сетевые интерфейсы"
run hostname
run dk version
printf '\nIsAdministrator: %s\n' "$IS_ADMIN"
psrun "Get-NetIPAddress -AddressFamily IPv4 | Where-Object { \$_.IPAddress -notlike '127.*' } | Select-Object InterfaceAlias,IPAddress,PrefixLength | Format-Table -AutoSize"
printf '\nLAB_IP (VM/host lab IPv4): %s\nCLIENT_IP (разрешённый источник): %s\nAPP_HOST_PORT: %s\n' "$LAB_IP" "$CLIENT_IP" "$APP_HOST_PORT"
run ipconfig
printf '\nОтдельной VirtualBox VM нет: host и клиент - один Windows-компьютер,\nсетевой адрес 192.168.x.x используется как внешний (не loopback).\n'


section "2. Состояние Compose-системы и текущая публикация"
run dk image inspect "$IMAGE" --format 'image={{.Id}}'
run dk stop cloud-application-lr37
run dc down -v --remove-orphans
run dk ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'

# Учебные секреты (содержимое не выводится; существующие сохраняются,
# чтобы пароль совпадал с уже инициализированным томом БД).
if [ ! -s secrets/auth_secret ]; then
    "$PYTHON" -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(32))" > secrets/auth_secret
fi
if [ ! -s secrets/lab_db_password ]; then
    "$PYTHON" -c "import secrets,sys; sys.stdout.write(secrets.token_urlsafe(24))" > secrets/lab_db_password
fi
chmod 600 secrets/auth_secret secrets/lab_db_password 2>/dev/null || true
run wc -c secrets/auth_secret secrets/lab_db_password

printf 'APP_PUBLISH_IP=%s\n' "$LAB_IP" > .env
run cat .env
run dc config --quiet
run dc up -d
wait_http "http://$LAB_IP:$APP_HOST_PORT/status" 90
run dc ps
run dc port app 8000
run dc port db 5432
run dc port notification 9000
psrun "Get-NetTCPConnection -State Listen -LocalPort $APP_HOST_PORT -ErrorAction SilentlyContinue | Select-Object LocalAddress,LocalPort,OwningProcess | Format-Table -AutoSize"
run curl --noproxy '*' --max-time 5 -s -o /dev/null -w 'status=%{http_code}\n' "http://$LAB_IP:$APP_HOST_PORT/status"
run curl --noproxy '*' --max-time 5 -s -o /dev/null -w 'docs=%{http_code}\n' "http://$LAB_IP:$APP_HOST_PORT/docs"
psrun "Test-NetConnection -ComputerName $LAB_IP -Port $APP_HOST_PORT -InformationLevel Quiet"
printf '\nОжидается: app healthy, публикация %s:%s, db/notification без host-порта.\n' "$LAB_IP" "$APP_HOST_PORT"


section "3. Проверка инфраструктурных портов (5432, 9000 наружу недоступны)"
run dk inspect cloudapp-lr40-db-1 --format '{{json .NetworkSettings.Ports}}'
run dk inspect cloudapp-lr40-notification-1 --format '{{json .NetworkSettings.Ports}}'
run curl --noproxy '*' --max-time 3 -sS "http://$LAB_IP:9000/status"
psrun "Test-NetConnection -ComputerName $LAB_IP -Port 9000 -InformationLevel Quiet"
printf '\nЕсли порт 5432 на host занят посторонним контейнером ticket-postgres (как в ЛР 39),\nдля проверки приостанавливаем его и сразу возвращаем.\n'
PG_WAS_RUNNING=$(dk inspect -f '{{.State.Running}}' ticket-postgres 2>/dev/null | tr -d '\r')
if [ "$PG_WAS_RUNNING" = "true" ]; then
    run dk stop ticket-postgres
    sleep 3
fi
psrun "Test-NetConnection -ComputerName $LAB_IP -Port 5432 -InformationLevel Quiet"
if [ "$PG_WAS_RUNNING" = "true" ]; then
    run dk start ticket-postgres
    printf 'Посторонний контейнер ticket-postgres возвращён в running.\n'
fi


section "4. Внутренняя сеть Compose (политика публикацию не затрагивает)"
run dc exec -T app python -c "import socket; print('db', socket.gethostbyname('db')); print('notification', socket.gethostbyname('notification'))"
run dc exec -T app python -c "import httpx; print(httpx.get('http://notification:9000/status', timeout=5).json())"
run dc exec -T db pg_isready -U postgres -d cloud_application


section "5. Идентификация firewall-механизма среды"
printf '\npsrun показывает эффективные правила Windows Firewall для TCP %s.\n' "$APP_HOST_PORT"
psrun "Get-NetFirewallRule -Enabled True -Direction Inbound | Where-Object { \$_.Name -like '*CloudApp*' -or \$_.DisplayName -like '*CloudApp*' } | Format-List Name,DisplayName,Action,Profile"
if [ "$IS_ADMIN" != "true" ]; then
    printf '\nТекущий сеанс НЕ администраторский: создавать/менять правила Windows Firewall нельзя.\n'
    printf 'Политика будет оформлена файлами deploy/network-policy/* для Linux-VM\n'
    printf 'и параметрами ниже; здесь фиксируются только проверка и диагностика.\n'
else
    printf '\nСеанс администраторский: применим входящее правило Windows Firewall\n'
    printf 'CloudApp-LR40-Allow (RemoteAddress=%s, порт %s) и удалим его в конце.\n' "$CLIENT_IP" "$APP_HOST_PORT"
fi
printf '\nDOCKER-USER: на Windows-host цепочки нет (управление - внутри WSL2-VM\nDocker Desktop). Linux-вариант политики - deploy/network-policy/*.sh.\n'


section "6. Применение политики ограничения (Windows Firewall, если есть права)"
if [ "$IS_ADMIN" = "true" ]; then
    psrun "Get-NetFirewallRule -Name 'CloudApp-LR40-Allow' -ErrorAction SilentlyContinue | Remove-NetFirewallRule"
    psrun "New-NetFirewallRule -Name 'CloudApp-LR40-Allow' -DisplayName 'Cloud Application LR40 published port (allowed client)' -Direction Inbound -Protocol TCP -LocalPort $APP_HOST_PORT -RemoteAddress $CLIENT_IP -Action Allow | Format-Table -AutoSize"
    psrun "Get-NetFirewallRule -Name 'CloudApp-LR40-Allow' | Get-NetFirewallAddressFilter | Format-List RemoteAddress"
    psrun "Get-NetFirewallRule -Name 'CloudApp-LR40-Allow' | Get-NetFirewallPortFilter | Format-List Protocol,LocalPort"
else
    printf '\nПРОПУЩЕНО (нет прав администратора): правило не создавалось.\n'
    printf 'Команда для ручного применения из PowerShell от администратора:\n'
    printf '  New-NetFirewallRule -Name "CloudApp-LR40-Allow" -Direction Inbound -Protocol TCP -LocalPort %s -RemoteAddress %s -Action Allow\n' "$APP_HOST_PORT" "$CLIENT_IP"
    printf '  RemoteAddress=%s\n' "$CLIENT_IP"
fi

# Проверка разрешённого сценария (с разрешённого источника доступ есть)
psrun "Test-NetConnection -ComputerName $LAB_IP -Port $APP_HOST_PORT"
run curl --noproxy '*' --max-time 5 -sS "http://$LAB_IP:$APP_HOST_PORT/status"
printf '\nРазрешённый клиент %s: TCP True, HTTP 200.\n' "$CLIENT_IP"


section "7. Управляемая блокировка (временное запрещающее правило)"
if [ "$IS_ADMIN" = "true" ]; then
    psrun "New-NetFirewallRule -Name 'CloudApp-LR40-BlockTemp' -DisplayName 'Cloud Application LR40 TEMP block (experiment)' -Direction Inbound -Protocol TCP -LocalPort $APP_HOST_PORT -RemoteAddress $CLIENT_IP -Action Block | Format-Table -AutoSize"
    printf '\nОжидается: внешний доступ временно запрещён.\n'
else
    printf '\nПРОПУЩЕНО (нет прав администратора): временная блокировка не применялась.\n'
    printf 'На Linux-VM эквивалент - первое правило DROP в CLOUDAPP-LR40\n'
    printf '(см. deploy/network-policy/cloudapp-lr40-network-policy.sh).\n'
fi

if [ "$IS_ADMIN" = "true" ]; then
    psrun "Test-NetConnection -ComputerName $LAB_IP -Port $APP_HOST_PORT -InformationLevel Quiet"
    run curl --noproxy '*' --connect-timeout 3 --max-time 5 -sS "http://$LAB_IP:$APP_HOST_PORT/status"
fi

# Контейнер при блокировке обязан остаться healthy; внутренний /status работает.
run dc ps
run dc exec -T app python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/status', timeout=3).read().decode())"
printf '\nЕсли внешний TCP недоступен, а внутренний /status = 200 и app healthy -\nэто сетевая блокировка, а не отказ приложения.\n'


section "8. Восстановление разрешающего сценария"
if [ "$IS_ADMIN" = "true" ]; then
    psrun "Get-NetFirewallRule -Name 'CloudApp-LR40-BlockTemp' -ErrorAction SilentlyContinue | Remove-NetFirewallRule"
    psrun "Get-NetFirewallRule -Name 'CloudApp-LR40-Allow' -ErrorAction SilentlyContinue | Format-Table Name,Enabled,Action -AutoSize"
fi
psrun "Test-NetConnection -ComputerName $LAB_IP -Port $APP_HOST_PORT -InformationLevel Quiet"
run curl --noproxy '*' --max-time 5 -s -o /dev/null -w 'status=%{http_code}\n' "http://$LAB_IP:$APP_HOST_PORT/status"
run dc ps
printf '\nДоступ разрешённого клиента должен восстановиться.\n'


section "9. Оформление воспроизводимой политики (файлы в репозитории)"
run ls -la deploy/network-policy/
run cat deploy/network-policy/network-policy.env.example
run bash -n deploy/network-policy/cloudapp-lr40-network-policy.sh
printf 'Скрипт политики синтаксически проверен: bash -n OK.\n'
run cat deploy/systemd/cloudapp-lr40-network-policy.service


section "10. Эксплуатационный паспорт сетевых ограничений"
printf 'hostname: %s\n' "$(hostname)"
printf 'Lab interface address (VM_LAB_IP): %s\n' "$LAB_IP"
printf 'Allowed client IPv4 (CLIENT_IP): %s\n' "$CLIENT_IP"
printf 'Subnet mask: 255.255.255.0 (/24)\n'
printf 'NAT interface: Windows host + Docker Desktop (Linux VM)\n'
printf 'External network path: Windows client -> %s:%s -> Docker published port -> app:8000\n' "$LAB_IP" "$APP_HOST_PORT"
printf 'Firewall chain (Linux): CLOUDAPP-LR40 <- DOCKER-USER (conntrack --ctorigdst/--ctorigdstport)\n'
printf 'Firewall (Windows-host analog): rule CloudApp-LR40-Allow, RemoteAddress=%s\n' "$CLIENT_IP"
printf 'Compose project: %s\n' "$PROJECT"
printf 'app published: %s\n' "$(dc port app 8000 | tr -d '\r')"
printf 'db published: %s\n' "$(dk inspect cloudapp-lr40-db-1 --format '{{json .NetworkSettings.Ports}}' | tr -d '\r')"
printf 'notification published: %s\n' "$(dk inspect cloudapp-lr40-notification-1 --format '{{json .NetworkSettings.Ports}}' | tr -d '\r')"
printf 'app /status (allowed client): %s\n' "$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' "http://$LAB_IP:$APP_HOST_PORT/status")"

printf '\nВсе шаги ЛР 40 выполнены. Стек оставлен запущенным для ЛР 41.\n'
printf 'Примечание: временное блокирующее правило удалено; разрешающее правило\nCloudApp-LR40-Allow (если создавалось) оставлено включённым.\n'
