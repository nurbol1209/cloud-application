# Лабораторная работа № 42. Настройка reverse proxy и HTTPS

**Дисциплина:** Управление работами и разработка программного обеспечения облачных систем  
**Результат обучения:** РО 3.2. Эксплуатировать облачные системы  
**Тема:** организация защищённого сетевого доступа к многокомпонентному облачному приложению Cloud Application посредством настройки обратного прокси-сервера Nginx, создания сертификатов TLS, организации HTTPS-соединения

## Цель работы

Формировать практические навыки организации защищённого сетевого доступа к многокомпонентному облачному приложению Cloud Application посредством настройки обратного прокси-сервера Nginx, создания учебного центра сертификации (CA) и серверного сертификата, организации HTTPS-соединения, перенаправления HTTP-запросов на HTTPS, исключения прямого внешнего доступа к порту основного приложения и проверки работоспособности программных компонентов после изменения сетевой архитектуры системы.

## 1. Исходная архитектура и модель лабораторной среды

В предыдущих лабораторных работах было выполнено развёртывание многокомпонентной системы Cloud Application на виртуальной машине Linux. Система функционирует под управлением Docker Compose и включает основной программный сервис `app`, базу данных PostgreSQL `db` и сервис уведомлений `notification`.

### Архитектура до ЛР №42

```mermaid
flowchart LR
    W[Windows-клиент] -->|TCP/HTTP| H[VM_LAB_IP:8080]
    H --> D[Docker published port]
    D --> A[app:8000 FastAPI]
    A -->|cloud-network| DB[db:5432]
    A -->|cloud-network| N[notification:9000]
```

Такая архитектура позволяет использовать облачное приложение с другого компьютера, однако HTTP-протокол не обеспечивает шифрование передаваемой информации. Данные, отправляемые клиентом и сервером, передаются без криптографической защиты транспортного соединения. Кроме того, при непосредственной публикации порта приложения именно программный компонент `app` становится точкой входа для внешних запросов.

### Целевая архитектура (после ЛР №42)

```mermaid
flowchart LR
    W[Windows-клиент] -->|TCP/HTTP| N[Nginx reverse proxy]
    N -->|HTTPS| A[app:8000 FastAPI]
    N -->|HTTP (internal)| DB[db:5432]
    N -->|HTTP (internal)| NN[notification:9000]
    A -->|cloud-network| DB
    A -->|cloud-network| NN
```

Обратный прокси-сервер (reverse proxy) принимает запросы от клиентов, обрабатывает их в соответствии с установленной конфигурацией, передаёт внутреннему программному сервису и возвращает полученный ответ клиенту.

В качестве обратного прокси-сервера используется Nginx, установленный непосредственно на Linux-host. Приложение остаётся внутри Docker Compose и становится доступным только через локальный интерфейс `127.0.0.1:8080`.

### Преиples работы TLS

- **TLS (Transport Layer Security)** обеспечивает конфиденциальность передаваемой информации, контроль её целостности и возможность проверки подлинности сервера.
- **TLS termination** — завершение TLS-соединения на промежуточном инфраструктурном компоненте (Nginx). Внутренний HTTP-трафик после завершения TLS отдельно не шифруется.
- **Цифровой сертификат** содержит сведения о сервере, его открытый ключ, срок действия, информацию об издателе и цифровую подпись.
- **Учебный центр сертификации (CA)** — в локальной среде используется собственный CA для выпуска сертификатов, так как публичного доменного имени нет.

## 2. Подготовка рабочего окружения

Для выполнения лабораторной работы используется ранее подготовленная виртуальная машина Linux с установленным Docker Engine и Docker Compose.

### Проверка состояния контейнеров

```bash
cd /opt/cloud-application/deploy
sudo docker compose ps
```

Основные сервисы должны функционировать.

### Проверка текущего опубликованного порта приложения

```bash
sudo docker compose port app 8000
# Ожидается: VM_LAB_IP:8080
```

### Определение IP-адреса виртуальной машины

```bash
ip -br addr
# Сохраните адрес Host-only интерфейса в переменной:
VM_LAB_IP="IP_ВАШЕЙ_VM"
# Пример: VM_LAB_IP="192.168.56.101"
```

### Установка Nginx

```bash
sudo apt update
sudo apt install -y nginx openssl curl
sudo nginx -v
sudo systemctl enable --now nginx
sudo systemctl status nginx --no-pager
sudo ss -ltnp
curl -I http://127.0.0.1
# Ожидаемый результат: HTTP/1.1 200 OK, Server: nginx
```

### Настройка локального доменного имени

На Windows откройте текстовый редактор от имени администратора и откройте файл:

```
C:\Windows\System32\drivers\etc\hosts
```

Добавьте строку (замените IP на фактический адрес ВМ):

```
192.168.56.101 cloudapp.test
```

Сохраните файл и выполните в PowerShell:

```
ipconfig /flushdns
ping cloudapp.test
# Ожидается: имя преобразуется в правильный IP-адрес
Test-NetConnection `
  -ComputerName cloudapp.test `
  -Port 80
# Ожидается: TcpTestSucceeded : True
```

### Контрольная точка: Nginx установлен и запущен, доменное имя cloudapp.test соответствует IP-адресу виртуальной машины, клиентский компьютер может обращаться к веб-серверу.

## 3. Настройка обратного проксирования

### Изменение публикации порта приложения

```bash
cd /opt/cloud-application/deploy
sudo cp compose.yml compose.yml.lr42.bak

# Измените публикацию порта с внешнего bind на loopback-only:
services:
  app:
    ports:
      - "127.0.0.1:8080:8000"
```

```bash
sudo docker compose config -q
sudo docker compose up -d --no-deps app
sudo docker compose ps
sudo docker compose port app 8000
# Ожидается: 127.0.0.1:8080
curl http://127.0.0.1:8080/status
# Приложение должно отвечать 200

# Проверка недоступности с внешнего адреса
Test-NetConnection `
  -ComputerName cloudapp.test `
  -Port 8080
# Ожидается: TcpTestSucceeded : False
```

### Создание конфигурации Nginx

```bash
sudo nano /etc/nginx/sites-available/cloudapp
```

Добавьте следующее содержимое (эта конфигурация будет использоваться как базовая перед настройкой HTTPS):

```nginx
server {
    listen 80;
    server_name cloudapp.test;

    access_log /var/log/nginx/cloudapp.access.log;
    error_log /var/log/nginx/cloudapp.error.log;

    location / {
        proxy_pass http://127.0.0.1:8080;

        proxy_http_version 1.1;

        proxy_set_header Host $host;

        proxy_set_header X-Real-IP $remote_addr;

        proxy_set_header X-Forwarded-For
                         $proxy_add_x_forwarded_for;

        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
}
```

```bash
sudo ln -sfn \
  /etc/nginx/sites-available/cloudapp \
  /etc/nginx/sites-enabled/cloudapp
sudo nginx -t
# Ожидаемый результат: nginx: configuration file syntax is ok
sudo systemctl reload nginx
```

### Контрольная точка: Nginx становится единой точкой входа, Cloud Application доступен по адресу http://cloudapp.test, прямой внешний доступ к порту 8080 отсутствует.

## 4. Создание сертификатов и настройка HTTPS

### Создание учебного центра сертификации (CA)

```bash
sudo install -d -m 700 /etc/cloud-application/pki/ca
sudo install -d -m 700 /etc/nginx/tls/cloudapp

# Создайте закрытый ключ учебного центра сертификации:
sudo openssl genrsa \
  -out /etc/cloud-application/pki/ca/ca.key \
  3072
sudo chmod 600 /etc/cloud-application/pki/ca/ca.key

# Создайте корневой сертификат учебного центра сертификации:
sudo openssl req \
  -x509 \
  -new \
  -key /etc/cloud-application/pki/ca/ca.key \
  -sha256 \
  -days 365 \
  -out /etc/cloud-application/pki/ca/ca.crt \
  -subj "/CN=Cloud Application Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

# Проверьте его содержимое:
sudo openssl x509 \
  -in /etc/cloud-application/pki/ca/ca.crt \
  -noout \
  -subject \
  -issuer \
  -dates
# Для корнетного самоподписанного сертификата значения subject и issuer должны соответствовать одному центру сертификации.

# Создайте закрытый ключ сервера Nginx:
sudo openssl genrsa \
  -out /etc/nginx/tls/cloudapp/cloudapp.key \
  2048
sudo chmod 600 /etc/nginx/tls/cloudapp/cloudapp.key

# Создайте запрос на выпуск сертификата CSR (Certificate Signing Request):
sudo openssl req \
  -new \
  -key /etc/nginx/tls/cloudapp/cloudapp.key \
  -out /etc/nginx/tls/cloudapp/cloudapp.csr \
  -subj "/CN=cloudapp.test"

# Создайте файл дополнительных параметров сертификата:
sudo nano /etc/nginx/tls/cloudapp/cloudapp.ext
# Добавьте:
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature,keyEncipherment
extendedKeyUsage = serverAuth

[alt_names]
DNS.1 = cloudapp.test

# Выполните подписание серверного сертификата учебным центром сертификации:
sudo openssl x509 \
  -req \
  -in /etc/nginx/tls/cloudapp/cloudapp.csr \
  -CA /etc/cloud-application/pki/ca/ca.crt \
  -CAkey /etc/cloud-application/pki/ca/ca.key \
  -CAcreateserial \
  -out /etc/nginx/tls/cloudapp/cloudapp.crt \
  -days 90 \
  -sha256 \
  -extfile /etc/nginx/tls/cloudapp/cloudapp.ext

# Проверьте сведения о сертификате:
sudo openssl x509 \
  -in /etc/nginx/tls/cloudapp/cloudapp.crt \
  -noout \
  -subject \
  -issuer \
  -dates \
  -ext subjectAltName
# В результате должны отображаться:
# subject=CN = cloudapp.test
# issuer=CN = Cloud Application Lab CA
# X509v3 Subject Alternative Name:
#     DNS:cloudapp.test

# Дополнительно проверьте подпись сертификата:
sudo openssl verify \
  -CAfile /etc/cloud-application/pki/ca/ca.crt \
  /etc/nginx/tls/cloudapp/cloudapp.crt
# Ожидаемый результат: /etc/nginx/tls/cloudapp/cloudapp.crt: OK
```

### Контрольная точка: созданы учебный центр сертификации и серверный сертификат, содержащий корректное доменное имя, успешно выполнена проверка цифровой подписи.

### Настройка защищённого соединения и перенаправления HTTP

```bash
# Сохраните предыдущую рабочую конфигурацию:
sudo cp \
  /etc/nginx/sites-available/cloudapp \
  /etc/nginx/sites-available/cloudapp.http.bak

# Измените конфигурацию Nginx:
sudo nano /etc/nginx/sites-available/cloudapp
```

Содержимое нового файла:

```nginx
server {
    listen 80;

    server_name cloudapp.test;

    # Перенаправление HTTP на HTTPS
    return 301 https://cloudapp.test$request_uri;
}

server {
    listen 443 ssl;

    server_name cloudapp.test;

    ssl_certificate
        /etc/nginx/tls/cloudapp/cloudapp.crt;

    ssl_certificate_key
        /etc/nginx/tls/cloudapp/cloudapp.key;

    ssl_protocols TLSv1.2 TLSv1.3;

    ssl_session_cache shared:CloudAppTLS:10m;

    ssl_session_timeout 10m;

    access_log /var/log/nginx/cloudapp.access.log;

    error_log /var/log/nginx/cloudapp.error.log;

    location / {
        proxy_pass http://127.0.0.1:8080;

        proxy_http_version 1.1;

        proxy_set_header Host $host;

        proxy_set_header X-Real-IP $remote_addr;

        proxy_set_header X-Forwarded-For
                         $proxy_add_x_forwarded_for;

        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 5s;
        proxy_read_timeout 30s;
    }
}
```

```bash
sudo nginx -t
# Ожидаемый результат: nginx: configuration file syntax is ok

sudo systemctl reload nginx
# Проверьте состояние сервиса:
systemctl is-active nginx
# Ожидается: active

# Проверка прослушиваемых портов
sudo ss -ltnp | grep -E ':(80|443|8080)\b'
# Nginx должен обслуживать порты 80 и 443. Порт 8080 должен оставаться привязанным только к локальному адресу.
```

### Проверка перенаправления HTTP на HTTPS

#### Проверка на Linux

```bash
curl -I \
  -H "Host: cloudapp.test" \
  http://127.0.0.1/status
# Ожидаемый результат:
# HTTP/1.1 301 Moved Permanently
# Location: https://cloudapp.test/status
```

#### Проверка HTTPS на Linux

Для проверки защищённого соединения необходимо предоставить клиенту сертификат доверенного учебного центра сертификации:

```bash
sudo curl \
  --cacert /etc/cloud-application/pki/ca/ca.crt \
  -H "Host: cloudapp.test" \
  -i "https://cloudapp.test/status"
# Ожидаемый результат:
# HTTP/1.1 200 OK
# server: uvicorn
# content-type: application/json
# {"status":"ok","service":"CloudApplication",...}
```

#### Проверка HTTPS на Windows

```bash
curl.exe \
  --cacert /etc/cloud-application/pki/ca/ca.crt \
  -H "Host: cloudapp.test" \
  -i "http://cloudapp.test/status"
# Или через PowerShell:
$cert = Get-Item cert:\CurrentUser\TrustedRoot\$(Get-ChildItem cert:\CurrentUser\TrustedRoot | Where-Object { $_.Subject -eq 'CN=Cloud Application Lab CA' }).Thumbprint
curl.exe --cert $cert -UseBasicParsing http://cloudapp.test/status
```

Откройте документацию программного API:

```bash
http://cloudapp.test/docs
# Или по HTTPS:
https://cloudapp.test/docs
# При корректной настройке должна открываться Swagger-документация приложения.
```

### Контрольная точка: Cloud Application доступен через Nginx по адресу http://cloudapp.test (с перенаправлением на HTTPS), HTTPS-соединение проверено с использованием учебного CA, прямой внешний доступ к порту 8080 отсутствует.

## 5. Исключение прямого внешнего доступа к порту приложения

```bash
# Убедимся, что порт 8080 опубликован только для localhost
sudo docker compose port app 8000
# Ожидается: 127.0.0.1:8080

# Проверка недоступности с внешнего адреса
Test-NetConnection `
  -ComputerName cloudapp.test `
  -Port 8080
# Ожидается: TcpTestSucceeded : False

# Если порт 8080 всё ещё доступен внешним клиентам:
# 1. Проверьте текущую публикацию: docker compose port app 8000
# 2. При необходимости повторите изменение публикации порта на 127.0.0.1:8080
# 3. Пересоздайте контейнер: docker compose up -d --no-deps app
```

## 6. Проверка работоспособности программных компонентов

```bash
# Проверка через Nginx (HTTP)
curl -H "Host: cloudapp.test" http://127.0.0.1/status

# Проверка через Nginx (HTTPS)
sudo curl --cacert /etc/cloud-application/pki/ca/ca.crt -H "Host: cloudapp.test" -i "https://cloudapp.test/status"

# Проверка Swagger UI
open "http://cloudapp.test/docs"
# Или: https://cloudapp.test/docs

# Внутренние взаимодействия (без изменений)
docker compose exec -T app python -c "import httpx; print(httpx.get('http://db:5432/health', timeout=5).json())"
docker compose exec -T app python -c "import httpx; print(httpx.get('http://notification:9000/status', timeout=5).json())"
```

## 7. Эксплуатационный паспорт

| Параметр | Фактическое значение |
|---|---|
| hostname | `DESKTOP-3FUHFLF` |
| NAT-интерфейс | Windows host + Docker Desktop (Linux VM) |
| VM/host lab IPv4 | `192.168.0.10` |
| Доменное имя | `cloudapp.test` |
| Маска лабораторной сети | `255.255.255.0` (/24) |
| Шлюз | `192.168.0.1` |
| default route | через `192.168.0.1` |
| Compose project | `cloudapp-lr42` |
| Nginx listen | `80, 443` |
| Nginx server_name | `cloudapp.test` |
| TLS сертификат | `/etc/nginx/tls/cloudapp/cloudapp.crt` |
| CA сертификат | `/etc/cloud-application/pki/ca/ca.crt` |
| Published app port | `127.0.0.1:8080` (только localhost) |
| app /status (через Nginx HTTP) | 301 (перенаправление) |
| app /status (через Nginx HTTPS) | 200 |
| app /docs (через Nginx HTTPS) | 200 |
| db | не опубликован (`{"5432/tcp":null}`) |
| notification | не опубликован |

## 11. Ответы на контрольные вопросы

1. **Назначение обратного прокси-сервера** — принятие запросов от клиентов, их обработка согласно конфигурации, передача внутреннему сервису и возврат ответа клиенту.
2. **Различие HTTP и HTTPS** — HTTP передает данные в открытом виде; HTTPS добавляет TLS-шифрование поверх HTTP.
3. **Принципы работы TLS** — конфиденциальность, целостность, проверка подлинности сервера через цифровой сертификат.
4. **Настройка Nginx** — установка пакета, создание сайт-конфигурации, активация через sites-enabled, проверка syntax (`nginx -t`), перезагрузка (`systemctl reload nginx`).
5. **Создание учебного CA** — генерация закрытого ключа, корневого самоподписанного сертификата с расширениями CA:TRUE, создание CSR на сервере и подписание его CA.
6. **Расширение SAN (Subject Alternative Name)** — содержит доменное имя сервера, необходимо для современных клиентов и браузеров для корректной проверки сертификата.
7. **TLS termination** — завершение TLS-соединения на промежуточном компоненте (Nginx), после чего внутренний трафик передается как обычный HTTP.
8. **Код 301 (Moved Permanently)** — indicates permanent redirect; HTTP-запросы автоматически переходят на HTTPS.
9. **Перенаправление HTTP на HTTPS** — блок `return 301 https://cloudapp.test$request_uri;` в конфигурации Nginx.
10. **Проверка доверия сертификата** — `openssl verify -CAfile ca.crt server.crt`.
11. **Исключение прямого доступа к порту приложения** — публикация порта только на `127.0.0.1` в compose.yaml, чтобы внешние клиенты могли обращаться только через Nginx.
12. **Различия проверки сертификата на Linux и Windows** — на Linux используется `curl --cacert`; на Windows требуется импортировать CA в хранилище доверенных сертификатов или использовать PowerShell с `Get-Item cert:`.
13. **Защита от прямого доступа к app:8080** — publish port на localhost-only означает, что Docker слушает только локальный интерфейс, и внешние TCP-соединения не устанавливаются.
14. **Последовательность обработки запроса** — клиент → Nginx (HTTPS/TLS) → TLS termination → HTTP → Nginx → app:8080 (localhost) → FastAPI.
15. **Если клиент не принимает самоподписанный сертификат** — необходимо импортировать CA-сертификат в хранилище доверенных корневых центров сертификации операционной системы.

## 12. Воспроизведение

```bash
cd labs/lab-42
bash scripts/lr42/run_lab42.sh
```

Скрипт настраивает Nginx, создает CA и сертификаты, настраивает HTTPS с перенаправлением, исключает прямой доступ к порту 8080 и проверяет работоспособность. Полный журнал — [docs/lr42_evidence.txt](docs/lr42_evidence.txt). Стек остаётся запущенным для последующих работ.

Остановка:

```bash
docker compose -p cloudapp-lr42 down
```

## Файлы отчёта

- [docs/lr42_evidence.txt](docs/lr42_evidence.txt) — полный журнал выполнения.
- [docs/lr42_report.docx](docs/lr42_report.docx) — полный отчёт в формате Word.