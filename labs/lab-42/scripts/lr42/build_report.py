"""Сборка отчёта ЛР 40: диаграммы PNG + DOCX (шаблон lab-39)."""

from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

LAB = Path(__file__).resolve().parents[2]
DOCS = LAB / "docs"
DOCS.mkdir(exist_ok=True)

FONT_REG = r"C:\Windows\Fonts\arial.ttf"
FONT_BOLD = r"C:\Windows\Fonts\arialbd.ttf"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, size)


def center_text(draw, box, text, fnt, fill=(20, 20, 20)):
    x1, y1, x2, y2 = box
    lines = text.split("\n")
    heights = [draw.textbbox((0, 0), line, font=fnt)[3] for line in lines]
    total = sum(heights) + (len(lines) - 1) * 8
    y = y1 + (y2 - y1 - total) / 2
    for line, h in zip(lines, heights):
        w = draw.textbbox((0, 0), line, font=fnt)[2]
        draw.text((x1 + (x2 - x1 - w) / 2, y), line, font=fnt, fill=fill)
        y += h + 8


def box(draw, rect, text, fill, outline, radius=14, fnt=None):
    draw.rounded_rectangle(rect, radius=radius, fill=fill, outline=outline, width=3)
    center_text(draw, rect, text, fnt or font(22))


def arrow(draw, start, end, text="", fnt=None, fill=(70, 70, 70)):
    draw.line([start, end], fill=fill, width=4)
    x1, y1 = start
    x2, y2 = end
    dx, dy = x2 - x1, y2 - y1
    length = max((dx * dx + dy * dy) ** 0.5, 1)
    ux, uy = dx / length, dy / length
    px, py = -uy, ux
    tip = (x2, y2)
    left = (x2 - ux * 16 + px * 7, y2 - uy * 16 + py * 7)
    right = (x2 - ux * 16 - px * 7, y2 - uy * 16 - py * 7)
    draw.polygon([tip, left, right], fill=fill)
    if text:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        f = fnt or font(18)
        w = draw.textbbox((0, 0), text, font=f)[2]
        draw.rectangle([mx - w / 2 - 5, my - 15, mx + w / 2 + 5, my + 15], fill="white")
        draw.text((mx - w / 2, my - 12), text, font=f, fill=fill)


def set_cell_bg(cell, color: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), color)
    tc_pr.append(shd)


def repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def set_cell_text(cell, text: str, bold: bool = False, size: int = 10):
    cell.text = ""
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run(text)
    run.bold = bold
    run.font.size = Pt(size)
    run.font.name = "Times New Roman"


def table(doc, headers, rows, widths=None, size=10):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0]
    repeat_header(hdr)
    for cell, name in zip(hdr.cells, headers):
        set_cell_text(cell, name, bold=True, size=size)
        set_cell_bg(cell, "D9E2F3")
    for row in rows:
        cells = t.add_row().cells
        for cell, value in zip(cells, row):
            set_cell_text(cell, str(value), size=size)
    if widths:
        for row in t.rows:
            for cell, width in zip(row.cells, widths):
                cell.width = Cm(width)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def para(doc, text, bold=False, italic=False, size=12, align="justify", space_after=6, first_line=1.25):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = 1.15
    if align == "justify":
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    elif align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "left":
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    if first_line and align == "justify":
        p.paragraph_format.first_line_indent = Cm(first_line)
    run = p.add_run(text)
    run.bold = bold
    run.italic = italic
    run.font.size = Pt(size)
    return p


def code(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.6)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.0
    run = p.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(8.5)
    rpr = run._element.get_or_add_rPr()
    rfonts = OxmlElement("w:rFonts")
    rfonts.set(qn("w:ascii"), "Consolas")
    rfonts.set(qn("w:hAnsi"), "Consolas")
    rpr.append(rfonts)
    ppr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), "F2F2F2")
    ppr.append(shd)


def caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(10)
    run = p.add_run(text)
    run.italic = True
    run.font.size = Pt(10)


def heading(doc, text, level=1):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.name = "Times New Roman"
        run.font.color.rgb = RGBColor(0, 0, 0)
        run.font.size = Pt(16 if level == 1 else 13)
    h.paragraph_format.space_before = Pt(14 if level == 1 else 10)
    h.paragraph_format.space_after = Pt(6)


def add_page_number(paragraph):
    run = paragraph.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run._r.append(fld_begin)
    run._r.append(instr)
    run._r.append(fld_end)
    run.font.size = Pt(10)




def build_arch_diagram(path: Path):
    img = Image.new("RGB", (1700, 820), "white")
    d = ImageDraw.Draw(img)
    d.text((40, 24), "Рисунок 1. Исходная и целевая архитектура (ЛР 42)", font=font(26, True), fill=(10, 10, 10))
    box(d, (40, 150, 330, 290), "Windows-клиент\nбраузер / curl", "#DCE9F7", "#2F5597")
    box(d, (430, 140, 760, 300), "ДО: прямой доступ\nVM_IP:8080 → app", "#FCE4EC", "#C00000", fnt=font(19))
    box(d, (860, 140, 1190, 300), "ПОСЛЕ: Nginx\n:80 → 301 → :443\nTLS termination", "#E2F0D9", "#548235", fnt=font(19))
    box(d, (1290, 150, 1600, 290), "app:8000\n(FastAPI)\nтолько loopback", "#FFF2CC", "#BF9000")
    arrow(d, (330, 220), (430, 220), "HTTP", fnt=font(16))
    arrow(d, (760, 220), (860, 220), "→", fnt=font(16))
    arrow(d, (1190, 220), (1290, 220), "HTTP внутри", fnt=font(16))
    d.rounded_rectangle((860, 420, 1640, 720), radius=18, outline="#7F7F7F", width=3, fill="#F7F7F7")
    d.text((885, 672), "внутренняя сеть Compose (без изменений)", font=font(18), fill=(90, 90, 90))
    box(d, (900, 500, 1200, 630), "db\n5432", "#EDE7F6", "#5B3F98", fnt=font(20))
    box(d, (1290, 500, 1600, 630), "notification\n9000", "#EDE7F6", "#5B3F98", fnt=font(20))
    d.text((40, 360), "HTTPS шифрует участок клиент ↔ Nginx", font=font(20, True), fill=(192, 0, 0))
    d.text((40, 405), "Внутренний HTTP после TLS termination\nотдельно не шифруется", font=font(19), fill=(90, 90, 90))
    d.text((430, 360), "Прямой :8080 с внешнего адреса закрыт:\nпубликация только 127.0.0.1:8080", font=font(18), fill=(90, 90, 90))
    img.save(path, "PNG")


def build_tls_diagram(path: Path):
    img = Image.new("RGB", (1400, 740), "white")
    d = ImageDraw.Draw(img)
    d.text((40, 24), "Рисунок 2. Выпуск сертификата и обработка запроса", font=font(25, True), fill=(10, 10, 10))
    steps = [
        ("Учебный CA", "ключ + корневой сертификат (CA:TRUE, 1 год)"),
        ("Серверный сертификат", "CSR + подпись CA, SAN DNS:cloudapp.test (90 дней)"),
        ("Клиент доверяет CA", "openssl verify OK / импорт в Windows Root"),
        ("Запрос через прокси", ":80 → 301 → :443 TLS → proxy → app:8000"),
    ]
    y = 110
    for i, (title, detail) in enumerate(steps):
        d.rounded_rectangle((120, y, 1280, y + 105), radius=14, fill="#DCE9F7", outline="#2F5597", width=3)
        d.text((145, y + 16), title, font=font(24, True), fill=(20, 40, 90))
        d.text((145, y + 52), detail, font=font(19), fill=(40, 40, 40))
        if i < len(steps) - 1:
            arrow(d, (700, y + 105), (700, y + 135))
        y += 140
    img.save(path, "PNG")


def build_docx(arch_png: Path, tls_png: Path, out: Path):
    doc = Document()
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.left_margin = Cm(2.5)
    section.right_margin = Cm(1.5)
    section.top_margin = Cm(2)
    section.bottom_margin = Cm(2)
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.paragraph_format.space_after = Pt(6)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number(footer)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(90)
    run = p.add_run("ОТЧЁТ")
    run.bold = True
    run.font.size = Pt(30)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run("по лабораторной работе № 42")
    run.font.size = Pt(18)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(30)
    run = p.add_run("Настройка reverse proxy и HTTPS")
    run.bold = True
    run.font.size = Pt(20)
    para(doc, "Дисциплина: «Управление работами и разработка программного обеспечения облачных систем»", align="center", first_line=0)
    para(doc, "Результат обучения: РО 3.2. Эксплуатировать облачные системы", align="center", first_line=0)
    para(doc, "Объект: многокомпонентная система Cloud Application (Docker Compose + Nginx)", align="center", first_line=0)
    doc.add_paragraph()
    t = doc.add_table(rows=4, cols=2)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for row, (key, value) in zip(t.rows, [
        ("Выполнил", "студент ______________________"),
        ("Группа", "______________________"),
        ("Проверил", "преподаватель ______________________"),
        ("Дата выполнения", "09.12.2026"),
    ]):
        set_cell_text(row.cells[0], key, bold=True, size=12)
        set_cell_text(row.cells[1], value, size=12)
        row.cells[0].width = Cm(5)
        row.cells[1].width = Cm(10)
    doc.add_paragraph()
    para(doc, "2026", align="center", first_line=0, size=14)
    doc.add_page_break()

    heading(doc, "Содержание", 1)
    for item in [
        "1. Цель работы", "2. Исходная и целевая архитектура", "3. Подготовка и доменное имя",
        "4. Обратное проксирование (HTTP)", "5. Учебный CA и серверный сертификат",
        "6. HTTPS и перенаправление HTTP→HTTPS", "7. Закрытие прямого доступа к :8080",
        "8. Эксплуатационный паспорт", "9. Ответы на контрольные вопросы", "10. Вывод",
        "Приложение А. Воспроизведение", "Приложение Б. Файлы отчёта",
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(item)
        run.font.size = Pt(12)
    doc.add_page_break()

    heading(doc, "1. Цель работы", 1)
    para(doc, "Организовать защищённый сетевой доступ к Cloud Application: исследовать существующую архитектуру, установить и настроить обратный прокси-сервер Nginx, организовать проксирование к контейнеризированному приложению, создать учебный центр сертификации и серверный сертификат, настроить HTTPS-соединение, автоматическое перенаправление HTTP на HTTPS, исключить прямой внешний доступ к порту основного приложения и проверить работоспособность компонентов после изменения архитектуры. Конфигурация оформлена воспроизводимо (deploy/nginx/*) и оставлена работающей.")

    heading(doc, "2. Исходная и целевая архитектура", 1)
    para(doc, "До ЛР 42 клиент обращался напрямую к опубликованному порту VM_IP:8080 → app:8000 по незашифрованному HTTP; приложение само было точкой входа. Обратный прокси действует от имени инфраструктуры: принимает запрос клиента, передаёт внутреннему сервису и возвращает ответ. На Linux-VM по заданию Nginx ставится на хост, приложение остаётся в Compose и публикуется только на 127.0.0.1:8080; TLS завершается на Nginx (TLS termination), после чего внутренний HTTP не шифруется. В фактической Windows-среде хостового Nginx нет, поэтому прокси поднят отдельным контейнером cloudapp-lr42-nginx в той же внешней сети Compose cloudapp-lr40_cloud-network и обращается к app:8000 напрямую по Docker-DNS (вариант proxy_pass на 127.0.0.1:8080 изнутри контейнера был бы обращением к самому Nginx и давал 502 — это диагностировано и исправлено).")
    doc.add_picture(str(arch_png), width=Cm(16.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 1 — Исходная и целевая архитектура с обратным проксированием")

    heading(doc, "3. Подготовка и доменное имя", 1)
    para(doc, "Проверены контейнеры и публикация app (192.168.0.20:8080 на момент старта). LAB_IP определён автоматически (192.168.0.20). Для доменного имени cloudapp.test (зона .test регистрации не требует) оператору предлагается добавить запись в hosts Windows-клиента: 192.168.0.20 cloudapp.test и выполнить ipconfig /flushdns, ping cloudapp.test, Test-NetConnection :80 — локальная проверка в сценарии идёт через Host/:resolve без изменения системного hosts. На Linux-VM шаги установки: sudo apt install -y nginx openssl curl, systemctl enable --now nginx, проверка ss -ltnp и curl -I http://127.0.0.1.")
    code(doc, """# Windows-клиент (от администратора), файл C:\\Windows\\System32\\drivers\\etc\\hosts:
192.168.0.20 cloudapp.test
PS> ipconfig /flushdns; ping cloudapp.test; Test-NetConnection -ComputerName cloudapp.test -Port 80""")

    heading(doc, "4. Обратное проксирование (HTTP)", 1)
    para(doc, "Публикация app изменена с сетевого bind на loopback-only через Compose-переменную: APP_PUBLISH_IP=127.0.0.1, пересоздан только сервис app (docker compose up -d --no-deps --force-recreate app). Проверка: docker compose port app 8000 → 127.0.0.1:8080, локальный curl 200, по сетевому адресу 192.168.0.20:8080 — TcpTestSucceeded=False. Базовая HTTP-конфигурация Nginx (deploy/nginx/cloudapp.http.conf, на Linux-VM — /etc/nginx/sites-available/cloudapp): listen 80, server_name cloudapp.test, location / с proxy_pass на приложение, proxy_http_version 1.1 и заголовками Host, X-Real-IP, X-Forwarded-For, X-Forwarded-Proto, таймауты connect 5s/read 30s. Заголовки X-Forwarded-* доверяются только от известного прокси.")
    code(doc, """location / {
    proxy_pass http://app:8000;   # Linux-VM (хост-Nginx): http://127.0.0.1:8080
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_connect_timeout 5s; proxy_read_timeout 30s;
}""")

    heading(doc, "5. Учебный CA и серверный сертификат", 1)
    doc.add_picture(str(tls_png), width=Cm(14.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 2 — Выпуск сертификата и обработка запроса")
    para(doc, "Созданы каталоги PKI с правами 0700. Корневой учебный CA: ключ RSA 3072 (600) и самоподписанный сертификат CN=Cloud Application Lab CA на 365 дней с basicConstraints CA:TRUE и keyUsage keyCertSign,cRLSign. Сервер Nginx: ключ RSA 2048 (600), CSR CN=cloudapp.test, сертификат подписан CA на 90 дней с SAN DNS:cloudapp.test (без SAN современные клиенты отклоняют сертификат). Проверка: openssl x509 показывает subject/issuer/dates и SAN; openssl verify -CAfile ca.crt cloudapp.crt → OK. На Linux-VM пути: /etc/cloud-application/pki/ca/* и /etc/nginx/tls/cloudapp/*; в фактической Windows-среде — deploy/nginx/tls/* (закрытые ключи в .gitignore). В промышленной среде ключ корневого CA хранится отдельно под повышенной защитой.")
    code(doc, """$ openssl x509 -in cloudapp.crt -noout -subject -issuer -dates -ext subjectAltName
subject=CN=cloudapp.test
issuer=CN=Cloud Application Lab CA
X509v3 Subject Alternative Name: DNS:cloudapp.test
$ openssl verify -CAfile ca.crt cloudapp.crt
cloudapp.crt: OK""")

    heading(doc, "6. HTTPS и перенаправление HTTP→HTTPS", 1)
    para(doc, "Финальная конфигурация (deploy/nginx/cloudapp.https.conf): сервер :80 возвращает 301 https://cloudapp.test$request_uri; сервер :443 ssl использует сертификат и ключ, ssl_protocols TLSv1.2 TLSv1.3, ssl_session_cache/timeout, журналы cloudapp.access/error.log и тот же location / с proxy_pass. Для API-клиентов предпочтительнее сразу HTTPS: редирект 301 может превратить POST в GET. Проверка nginx -t успешна; фактические результаты: HTTP → 301 Location https://cloudapp.test/status, HTTPS /status = 200, /docs = 200 (curl с --cacert учебного CA и --resolve на 127.0.0.1; флаг --ssl-no-revoke нужен schannel из-за отсутствия проверки отзыва для учебного CA). На Windows-клиенте для работы без предупреждений CA импортируется в Cert:\\LocalMachine\\Root командой Import-Certificate.")
    code(doc, """$ curl -I -H "Host: cloudapp.test" http://127.0.0.1/status
HTTP/1.1 301 Moved Permanently
Location: https://cloudapp.test/status
$ curl --cacert ca.crt --resolve cloudapp.test:443:127.0.0.1 https://cloudapp.test/status
HTTP/1.1 200 OK  {\"status\":\"ok\",...}
$ curl --cacert ca.crt ... https://cloudapp.test/docs   # 200""")

    heading(doc, "7. Закрытие прямого доступа к :8080", 1)
    table(doc, ["Проверка", "Ожидание", "Факт"], [
        ("docker compose port app 8000", "127.0.0.1:8080", "127.0.0.1:8080"),
        ("Test-NetConnection LAB_IP:8080", "False", "False"),
        ("curl LAB_IP:8080/status", "отказ (7)", "Failed to connect"),
        ("curl 127.0.0.1:8080/status", "200", "200"),
        ("HTTPS через Nginx :443 /status,/docs", "200", "200 / 200"),
        ("HTTP :80 /status", "301 → HTTPS", "301"),
        ("app→notification, pg_isready db", "доступны", "running / accepting"),
    ], widths=[7.0, 4.5, 5.5])

    heading(doc, "8. Эксплуатационный паспорт", 1)
    table(doc, ["Параметр", "Фактическое значение"], [
        ("hostname", "DESKTOP-3FUHFLF"),
        ("LAB_IP / домен", "192.168.0.20 / cloudapp.test"),
        ("Compose project", "cloudapp-lr40 (+ nginx отдельным проектом)"),
        ("Nginx", "контейнер cloudapp-lr42-nginx, 127.0.0.1:80/443 (Linux-VM: host + systemd)"),
        ("app published", "127.0.0.1:8080 → 8000 (только loopback)"),
        ("TLS", "deploy/nginx/tls/cloudapp.crt, CA deploy/nginx/tls/ca.crt, SAN=cloudapp.test"),
        ("Редирект", ":80 → 301 https://cloudapp.test$request_uri"),
        ("/status HTTPS / /docs HTTPS", "200 / 200"),
        ("Прямой LAB_IP:8080", "недоступен (False)"),
    ], widths=[6.0, 10.0])

    heading(doc, "9. Ответы на контрольные вопросы", 1)
    qa = [
        ("Назначение обратного прокси?", "Принимать запросы клиентов, применять конфигурацию (TLS, заголовки, таймауты) и передавать сервису."),
        ("HTTP против HTTPS?", "HTTP незашифрован; HTTPS — HTTP поверх TLS с шифрованием, целостностью и проверкой сервера."),
        ("TLS и сертификат?", "Сервер предъявляет сертификат с открытым ключом и подписью CA; клиент проверяет цепочку доверия и имя (SAN)."),
        ("TLS termination?", "Расшифровка на Nginx; дальше приложению идёт обычный HTTP по локальной сети."),
        ("Зачем учебный CA?", "Публичного домена нет; собственный CA выпускает локально доверяемый сертификат."),
        ("SAN?", "Subject Alternative Name: DNS-имя внутри сертификата, обязательное для современных браузеров."),
        ("Редирект 301?", "Постоянное перенаправление :80 на https://cloudapp.test$request_uri."),
        ("Оговорка про POST и 301?", "Клиент может превратить POST в GET при редиректе; API вызывать сразу по HTTPS."),
        ("Как закрыть прямой :8080?", "Публикация только 127.0.0.1:8080 в compose; снаружи остаётся только Nginx :80/:443."),
        ("Проверка доверия на Windows?", "CA импортируется в Cert:\\LocalMachine\\Root; curl --cacert/--ssl-no-revoke для учебного CA."),
        ("Ошибка 502 в этой работе?", "proxy_pass на 127.0.0.1 из контейнера Nginx вёл на самого себя; исправлено на app:8000 по Docker-DNS."),
    ]
    for number, (question, answer) in enumerate(qa, start=1):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.1
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r1 = p.add_run(f"{number}. {question} ")
        r1.bold = True
        r1.font.size = Pt(11)
        r2 = p.add_run(answer)
        r2.font.size = Pt(11)

    heading(doc, "10. Вывод", 1)
    para(doc, "Cloud Application переведён за обратный прокси: прямой порт 8080 опубликован только на loopback и с внешнего адреса недоступен, HTTP перенаправляется (301) на HTTPS, HTTPS /status и /docs отвечают 200 по сертификату учебного CA с SAN cloudapp.test (openssl verify OK), внутренние взаимодействия app→db/notification сохранены. Конфигурации Nginx (HTTP- и HTTPS-варианты) и compose-обёртка прокси сохранены в deploy/nginx/*; Nginx и Compose оставлены работающими, профиль VM-снапшота after-lr42-reverse-proxy-https рекомендован заданием.")

    heading(doc, "Приложение А. Воспроизведение", 1)
    code(doc, """cd labs/lab-42
bash scripts/lr42/run_lab42.sh""")
    para(doc, "Сценарий: исходная публикация → loopback-only → CA и сертификат → запуск Nginx-контейнера → проверки 301/HTTPS/закрытого :8080 и внутренних сервисов, паспорт. Журнал — docs/lr42_evidence.txt. Остановка прокси: docker compose -f deploy/nginx/docker-compose.yml down. На Linux-VM: конфиги в /etc/nginx/sites-available/cloudapp, ключи в /etc/nginx/tls/cloudapp/, nginx -t и systemctl reload nginx.")

    heading(doc, "Приложение Б. Файлы отчёта", 1)
    table(doc, ["Файл", "Содержание"], [
        ("labs/lab-42/deploy/nginx/cloudapp.http.conf", "базовая HTTP-конфигурация прокси"),
        ("labs/lab-42/deploy/nginx/cloudapp.https.conf", "301 на :80 + TLS :443"),
        ("labs/lab-42/deploy/nginx/docker-compose.yml", "Nginx отдельным контейнером (Windows)"),
        ("labs/lab-42/deploy/nginx/tls/cloudapp.crt / ca.crt", "серверный сертификат и CA (ключи не в Git)"),
        ("labs/lab-42/scripts/lr42/run_lab42.sh", "автоматизированный сценарий ЛР"),
        ("labs/lab-42/docs/lr42_evidence.txt", "полный журнал выполнения"),
        ("labs/lab-42/docs/lr42_report.docx", "настоящий отчёт"),
    ], widths=[8.5, 7.5])

    doc.core_properties.title = "Отчёт по лабораторной работе № 42"
    doc.core_properties.subject = "Настройка reverse proxy и HTTPS"
    doc.core_properties.author = "Cloud Application project"
    doc.save(out)


if __name__ == "__main__":
    arch = DOCS / "lr42_arch.png"
    tls = DOCS / "lr42_tls.png"
    build_arch_diagram(arch)
    build_tls_diagram(tls)
    out = DOCS / "lr42_report.docx"
    build_docx(arch, tls, out)
    print(f"OK: {out} ({out.stat().st_size} bytes)")
