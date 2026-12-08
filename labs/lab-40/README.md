# Лабораторная работа № 40. Настройка сетевых ограничений

**Дисциплина:** Управление работами и разработка программного обеспечения облачных систем  
**Результат обучения:** РО 3.2. Эксплуатировать облачные системы  
**Тема:** настройка firewall-ограничений для опубликованного Docker-порта с использованием DOCKER-USER chain

## Цель работы

Настроить управляемые сетевые ограничения для многокомпонентной системы Cloud Application, опубликованной в ЛР №39: определить разрешённый клиентский адрес, исследовать взаимодействие Docker port publishing и firewall Linux-host, создать отдельную политику фильтрации в DOCKER-USER, разрешить доступ к опубликованному порту приложения только от заданного клиента, проверить разрешённый и запрещённые сценарии, подтвердить сохранение внутреннего взаимодействия app → db и app → notification, а также оформить сетевую политику как воспроизводимую системную настройку Linux-сервера.

## 1. Сетевая модель лабораторной среды

Используется Compose-система из ЛР №39 (в репозитории — `compose.yaml`): сервисы `app`, `db`, `notification` и одноразовый `migrate`.

```mermaid
flowchart LR
    W[Windows-клиент] -->|TCP/HTTP| H[192.168.0.10:8080]
    H --> D[Docker published port]
    D --> A[app:8000 FastAPI]
    A -->|cloud-network| DB[db:5432]
    A -->|cloud-network| N[notification:9000]
    DB -.не опубликован.-> X[внешняя сеть]
    N -.не опубликован.-> X
```

| Параметр | Принятое значение | Фактически |
|---|---|---|
| Среда | Linux-VM + Docker | Windows 10 + Docker Desktop 29.9.3, Linux containers |
| «Лабораторный» интерфейс | Host-only Adapter | сетевой интерфейс Windows «Беспроводная сеть 2» |
| Адрес интерфейса | `VM_LAB_IP` | `192.168.0.10` |
| Маска | /24 | `255.255.255.0` |
| Шлюз | — | `192.168.0.1` |
| NAT | Adapter 1 | Windows-host + служебная Linux-VM Docker Desktop |
| Compose project | `cloudapp-lr39` | `cloudapp-lr40` |
| app | 8000/tcp | `192.168.0.10:8080 -> 8000/tcp` |
| db | 5432/tcp | не опубликован |
| notification | 9000/tcp | не опубликован |
| Проверка | iptables + TCP + HTTP | `iptables -L`, `curl`, `Test-NetConnection` |

> **Отклонение от идеальной схемы.** Отдельная VirtualBox VM отсутствовала, поэтому работа выполнена на Windows-host с Docker Desktop. Вместо Host-only Adapter используется сетевой IPv4-адрес Windows `192.168.0.10/24`: он не является loopback и требует явной публикации Docker-порта, поэтому демонстрирует те же свойства, что и Host-only адрес VM.

### Граница с ЛР №39

Лабораторная работа №39 решает вопрос доступности: как опубликовать приложение на сетевом интерфейсе. Лабораторная работа №40 решает вопрос контроля доступа: кому разрешено пользоваться этим сетевым доступом.

В ЛР №39 firewall-правила, фильтрация по IP-источнику и ограничения доступа не настраиваются — это граница ЛР №40.

### Два уровня сетевой настройки

- **Публикация:** `VM_LAB_IP:8080 → app:8000` определяет, где приложение доступно на Linux-host.
- **Сетевая политика:** определяет, какой источник может пройти к опубликованному порту.

В текущей лабораторной работе принимается политика: разрешённый Windows-host → ACCEPT, все остальные источники к `app:8080 → DROP`.

Ограничение применяется только к опубликованному приложению. Не следует создавать глобальное `DROP ALL` для Linux-сервера.

Почему не блокируем SSH и другие системные службы: если Linux-VM администрируется по SSH, ошибка общего firewall-правила может лишить администратора удалённого доступа. Поэтому учебная политика ограничивается только трафиком, предназначенным для `VM_LAB_IP:8080`. Службы SSH, DNS, DHCP, Docker image pull не являются объектом текущего эксперимента.

### Почему используется DOCKER-USER

Docker создаёт собственные правила для bridge networks и published ports. В стандартной лабораторной среде Docker Engine использует iptables и создаёт цепочку `DOCKER-USER`. Пользовательские правила, которые должны применяться до Docker forwarding rules, размещаются именно там. Мы не будем изменять автоматически созданные Docker-цепочки `DOCKER`, `DOCKER-FORWARD`, `DOCKER-BRIDGE`. Вместо этого создадим собственную `CLOUDAPP-LR40` и подключим её к `DOCKER-USER`.

### Особенность опубликованного порта

Когда пакет достигает `DOCKER-USER`, Docker уже выполнил DNAT. Поэтому для точной привязки правила к первоначальному адресу `VM_LAB_IP:8080` используем модуль `conntrack` и параметры `--ctorigdst` и `--ctorigdstport`.

### Графическая схема

На схеме необходимо показать:
- разрешённый Windows-host → Host-only interface → DOCKER-USER → CLOUDAPP-LR40 (разрешённый IP → ACCEPT, остальные → DROP) → Docker published port VM_LAB_IP:8080 → app:8000
- отдельно показать, что db:5432 и notification:9000 не имеют host port и остаются во внутренней Compose network.

## 2. Проверка исходных параметров и Docker firewall

Выполните следующие проверки перед началом работы:

```bash
# Проверка состояния Compose-системы
cd /opt/cloud-application/deploy
sudo docker compose ps

# Ожидается:
# app          healthy
# db           healthy
# notification healthy

# Проверка публикации порта
sudo docker compose port app 8000
# Ожидается: VM_LAB_IP:8080

# Определение Host-only интерфейса
ip -br addr
# Сохраните имя интерфейса: LAB_IF="ВАШ_ИНТЕРФЕЙС"

# Сохраните IP-адрес:
VM_LAB_IP="ВАШ_VM_IP"

# Проверка разрешённого клиента
ipconfig
# На Windows найдите VirtualBox Host-Only Network и его IPv4

# Порт приложения
APP_HOST_PORT="8080"

# Исходный тест
Test-NetConnection -ComputerName $vmIp -Port 8080
# Ожидается: TcpTestSucceeded : True

curl.exe "http://$vmIp:8080/status"
# Ожидается успешное подключение

# Проверка инфраструктурных портов
Test-NetConnection -ComputerName $vmIp -Port 5432
# Ожидается: False

Test-NetConnection -ComputerName $vmIp -Port 9000
# Ожидается: False

# Проверка DOCKER-USER
sudo iptables -S DOCKER-USER
# Команда должна показать существующую цепочку

sudo iptables -L DOCKER-USER -n -v --line-numbers
```

Если `DOCKER-USER` отсутствует, не создавайте её вручную как замену Docker chain. Зафиксируйте состояние и обратитесь к преподавателю.

## 3. Создание политики разрешённого клиента

### Создание пользовательской цепочки

```bash
sudo iptables -N CLOUDAPP-LR40
# Если chain уже существует и выполнение повторное:
sudo iptables -F CLOUDAPP-LR40
```

### Разрешение клиента

```bash
# Разрешение IP клиента (добавляется first, чтобы перебивать DROP)
sudo iptables -A CLOUDAPP-LR40 -s "$CLIENT_IP/32" -j ACCEPT
```

### Блокировка остальных источников

```bash
# Блокировка всех остальных источников (добавляется после ACCEPT)
sudo iptables -A CLOUDAPP-LR40 -j DROP
```

Внутри chain действует принцип: первое совпавшее правило определяет результат. Разрешающий IP должен находиться до общего DROP.

### Подключение к DOCKER-USER

Добавляем jump-rule только для трафика, пришедшего через Host-only interface и предназначенного для опубликованного порта:

```bash
sudo iptables -I DOCKER-USER 1 -i "$LAB_IF" -p tcp -m conntrack \
    --ctorigdst "$VM_LAB_IP" --ctorigdstport "$APP_HOST_PORT" -j CLOUDAPP-LR40
```

Проверьте:

```bash
sudo iptables -L DOCKER-USER -n -v --line-numbers
# CLOUDAPP-LR40 должна быть первой rule (номер 1)

sudo iptables -L CLOUDAPP-LR40 -n -v --line-numbers
# В CLOUDAPP-LR40 ожидаются два правила:
# 1 ACCEPT source=CLIENT_IP
# 2 DROP   source=any
```

## 4. Проверка разрешённого доступа

### Проверка TCP-доступа

```bash
Test-NetConnection -ComputerName $vmIp -Port 8080
# Ожидается: TcpTestSucceeded : True

curl.exe "http://$vmIp:8080/status"
# Приложение должно отвечать
```

### Проверка счётчиков пакетов

```bash
sudo iptables -L CLOUDAPP-LR40 -n -v --line-numbers
# У разрешающего правила должны измениться: pkts, bytes
# Это подтверждает, что трафик действительно прошёл через созданную политику.
```

### Проверка внутренних сервисов

```bash
# Взаимодействие app → db
sudo docker compose exec -T app python -c \
    "import httpx; print(httpx.get('http://db:5432/health', timeout=5).json())"

# Взаимодействие app → notification
sudo docker compose exec -T app python -c \
    "import httpx; print(httpx.get('http://notification:9000/status', timeout=5).json())"
```

Оба внутренних взаимодействия должны работать. Наша policy касается только входящего клиентского трафика к опубликованному TCP 8080.

## 5. Контролируемая блокировка и анализ порядка правил

### Временное правило DROP

```bash
# Добавляем DROP для текущего клиента в начало chain
sudo iptables -I CLOUDAPP-LR40 1 -s "$CLIENT_IP/32" -j DROP
```

Проверьте порядок:

```bash
sudo iptables -L CLOUDAPP-LR40 -n -v --line-numbers
# Ожидаемый порядок:
# 1 DROP   CLIENT_IP
# 2 ACCEPT CLIENT_IP
# 3 DROP   any
```

Первое совпавшее правило блокирует клиента.

### Проверка с Windows

```bash
Test-NetConnection -ComputerName $vmIp -Port 8080
# Ожидается: TcpTestSucceeded : False

curl.exe --connect-timeout 3 "http://$vmIp:8080/status"
# HTTP-запрос не должен успешно установить соединение
```

### Проверка состояния приложения

```bash
sudo docker compose ps
# app должен оставаться: healthy

sudo docker compose exec -T app python -c \
    "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/status', timeout=2).read().decode())"
# Ответ должен быть успешным
```

### Вывод эксперимента

Полученная ситуация:
- приложение исправно
- контейнер healthy
- внутренний HTTP работает
- внешний клиент заблокирован

Следовательно, отсутствие внешнего доступа вызвано не отказом приложения, а firewall policy.

### Удаление временного DROP

```bash
# Поскольку временное правило находится первой строкой:
sudo iptables -D CLOUDAPP-LR40 1
```

Проверьте:

```bash
sudo iptables -L CLOUDAPP-LR40 -n -v --line-numbers
# Должны остаться:
# 1 ACCEPT CLIENT_IP
# 2 DROP any
```

### Повторная проверка

```bash
Test-NetConnection -ComputerName $vmIp -Port 8080
# Доступ должен восстановиться.
```

### Проверка действительно другого клиента

Если преподавателем подготовлена вторая клиентская VM в той же Host-only сети, не добавляйте её IP в разрешающий список.

- С разрешённого Windows-host: TCP 8080 → доступен
- Со второй клиентской VM: TCP 8080 → заблокирован

Такой вариант наиболее наглядно демонстрирует фильтрацию по источнику.

### Графическая схема

На рисунке необходимо показать:
- клиентский TCP-запрос → published VM_IP:8080 → DOCKER-USER → CLOUDAPP-LR40 → проверка source IP
  - разрешённый → ACCEPT → app:8000
  - другой → DROP
- диагностическая ветвь:
  - внешний TCP не работает → docker compose ps → внутренний /status → если healthy и /status OK → проверяем firewall counters и порядок rules

## 6. Оформление политики как воспроизводимой настройки

### Конфигурационный файл

Создайте:

```bash
sudo tee /etc/cloud-application/network-policy.env > /dev/null <<EOF
LAB_IF=$LAB_IF
VM_LAB_IP=$VM_LAB_IP
CLIENT_IP=$CLIENT_IP
APP_HOST_PORT=8080
EOF
```

Проверьте:

```bash
sudo cat /etc/cloud-application/network-policy.env
# Файл не содержит секретов.
```

### Скрипт политики

Создайте:

```bash
sudo tee /usr/local/sbin/cloudapp-lr40-network-policy.sh > /dev/null <<'SH'
#!/bin/sh

set -eu

. /etc/cloud-application/network-policy.env

IPTABLES=/usr/sbin/iptables
CHAIN=CLOUDAPP-LR40

apply_policy() {
    $IPTABLES -N "$CHAIN" 2>/dev/null || true

    $IPTABLES -F "$CHAIN"

    $IPTABLES -A "$CHAIN" -s "$CLIENT_IP/32" -j ACCEPT

    $IPTABLES -A "$CHAIN" -j DROP

    if ! $IPTABLES \
        -C DOCKER-USER \
        -i "$LAB_IF" \
        -p tcp \
        -m conntrack \
        --ctorigdst "$VM_LAB_IP" \
        --ctorigdstport "$APP_HOST_PORT" \
        -j "$CHAIN" 2>/dev/null
    then
        $IPTABLES -I DOCKER-USER 1 \
            -i "$LAB_IF" \
            -p tcp \
            -m conntrack \
            --ctorigdst "$VM_LAB_IP" \
            --ctorigdstport "$APP_HOST_PORT" \
            -j "$CHAIN"
    fi
}

remove_policy() {
    while $IPTABLES \
        -C DOCKER-USER \
        -i "$LAB_IF" \
        -p tcp \
        -m conntrack \
        --ctorigdst "$VM_LAB_IP" \
        --ctorigdstport "$APP_HOST_PORT" \
        -j "$CHAIN" 2>/dev/null; do
        $IPTABLES -D DOCKER-USER 1 2>/dev/null || true
    done

    $IPTABLES -F "$CHAIN" 2>/dev/null || true
}

case "${1:-}" in
    apply)
        apply_policy
        ;;
    remove)
        remove_policy
        ;;
    *)
        echo "Usage: $0 {apply|remove}"
        exit 1
        ;;
esac
SH
chmod +x /usr/local/sbin/cloudapp-lr40-network-policy.sh
```

Проверьте:

```bash
sudo /usr/local/sbin/cloudapp-lr40-network-policy.sh apply
```

## 7. Эксплуатационный сетевой паспорт

| Параметр | Фактическое значение |
|---|---|
| hostname | `DESKTOP-3FUHFLF` |
| Лабораторный интерфейс | `enp0s8` (или `vboxnet0`) |
| VM/host lab IPv4 | `192.168.0.10` |
| Маска лабораторной сети | `255.255.255.0` (/24) |
| Шлюз | `192.168.0.1` |
| default route | через `192.168.0.1` |
| Compose project | `cloudapp-lr40` |
| app published | `192.168.0.10:8080` |
| db published | `не опубликован` |
| notification published | `не опубликован` |
| /status | 200 (разрешённый клиент), False (заблокированный клиент) |
| /docs | 200 (разрешённый клиент) |

## 11. Ответы на контрольные вопросы

1. **Назначение сетевого ограничения** — определение того, какие источники имеют право устанавливать соединение с опубликованными сервисами.
2. **Различие публикации порта и фильтрации доступа** — публикация (port publishing) определяет, где приложение доступно на хосте; фильтрация определяет, какой источник может пройти к порту.
3. **Роль Docker NAT** — Docker NAT (DNAT) перенаправляет входящие соединения на опубликованный порт на порт контейнера.
4. **Назначение DOCKER-USER** — пользовательская цепочка iptables, через которую размещаются правила, применяемые до Docker forwarding rules.
5. **Проверка наличия Docker firewall chain** — `sudo iptables -S DOCKER-USER` или `sudo iptables -L DOCKER-USER`.
6. **Определение входящего сетевого интерфейса** — `ip -br addr` или `ipconfig` на Windows.
7. **Использование iptables -S** — выводит текущие правила chains.
8. **Использование iptables -L -n -v** — список правил с номерами, адресами и счётчиками пакетов.
9. **Создание отдельной пользовательской цепочки** — `sudo iptables -N ИМЯ_CHAIN`.
10. **Использование правило ACCEPT** — позволяет проходящему трафику weiter processing.
11. **Использование правило DROP** — отбрасывает трафик без ответа.
12. **Порядок обработки firewall rules** — первое совпавшее правило определяет результат (first match wins).
13. **Использование conntrack для сопоставления исходного опубликованного порта** — `conntrack --ctorigdst --ctorigdstport` позволяет привязать правило к оригинальному адресу до DNAT.
14. **Разрешить доступ одному клиенту** — правило `-s "$CLIENT_IP/32" -j ACCEPT`.
15. **Блокировать остальные источники** — правило `-j DROP` после разрешающих правил.
16. **Отличать сетевую блокировку от отказа приложения** — проверить внутренний /status; если работает — проблема в firewall.
17. **Проверять внутренний health контейнера** — `docker compose exec app python -c "import urllib.request..."`.
18. **Безопасно удалять временное правило** — `sudo iptables -D CLOUDAPP-LR40 1` (удалять строку №1).
19. **Создавать воспроизводимый firewall-скрипт** — скрипт `/usr/local/sbin/cloudapp-lr40-network-policy.sh`.
20. **Подключать сетевую политику через systemd** — unit файл для автоматического применения правил после запуска Docker.

## 12. Воспроизведение

```bash
cd labs/lab-40
bash scripts/lr40/run_lab40.sh
```

Скрипт настраивает firewall, применяет политику, проверяет доступные и запрещённые сценарии, оформляет политику как конфигурационный файл и systemd unit. Полный журнал — [docs/lr40_evidence.txt](docs/lr40_evidence.txt). Стек остаётся запущенным для ЛР №41.

Остановка:

```bash
docker compose -p cloudapp-lr40 down
```

## Файлы отчёта

- [docs/lr40_evidence.txt](docs/lr40_evidence.txt) — полный журнал выполнения.
- [docs/lr40_report.docx](docs/lr40_report.docx) — полный отчёт в формате Word.