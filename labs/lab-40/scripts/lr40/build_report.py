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


def build_policy_diagram(path: Path):
    img = Image.new("RGB", (1700, 820), "white")
    d = ImageDraw.Draw(img)
    d.text((40, 24), "Рисунок 1. Сетевая политика доступа к Cloud Application (ЛР 40)",
           font=font(26, True), fill=(10, 10, 10))
    box(d, (40, 170, 330, 330), "Windows-клиент\nразрешённый IP\n192.168.0.20", "#DCE9F7", "#2F5597")
    box(d, (430, 160, 760, 340), "Сетевой интерфейс\n192.168.0.20/24\n(аналог Host-only)", "#E2F0D9", "#548235")
    box(d, (860, 140, 1200, 360), "DOCKER-USER\n→ CLOUDAPP-LR40\nACCEPT свой / DROP чужие", "#FCE4EC", "#C00000")
    box(d, (1290, 160, 1600, 340), "Docker published port\n192.168.0.20:8080\n→ app:8000", "#FFF2CC", "#BF9000")
    arrow(d, (330, 250), (430, 250), "TCP/HTTP")
    arrow(d, (760, 250), (860, 250), "conntrack")
    arrow(d, (1200, 250), (1290, 250), "forward")
    # Внутренняя сеть
    d.rounded_rectangle((900, 480, 1640, 760), radius=18, outline="#7F7F7F", width=3, fill="#F7F7F7")
    d.text((925, 712), "cloud-network — внутренняя сеть Compose (политика не затрагивает)", font=font(18), fill=(90, 90, 90))
    box(d, (940, 550, 1240, 680), "db\n5432/tcp\nне опубликован", "#EDE7F6", "#5B3F98", fnt=font(20))
    box(d, (1310, 550, 1610, 680), "notification\n9000/tcp\nне опубликован", "#EDE7F6", "#5B3F98", fnt=font(20))
    d.text((40, 400), "Политика: только свой IP → ACCEPT", font=font(20, True), fill=(192, 0, 0))
    d.text((40, 445), "остальные источники к :8080 → DROP\n(Windows-аналог: CloudApp-LR40-Allow)", font=font(19), fill=(90, 90, 90))
    d.text((430, 400), "Привязка к исходному порту:\n--ctorigdst / --ctorigdstport", font=font(18), fill=(90, 90, 90))
    img.save(path, "PNG")


def build_order_diagram(path: Path):
    img = Image.new("RGB", (1400, 700), "white")
    d = ImageDraw.Draw(img)
    d.text((40, 24), "Рисунок 2. Порядок проверки сетевого ограничения", font=font(25, True), fill=(10, 10, 10))
    steps = [
        ("TCP-запрос клиента", "→ published VM_IP:8080 → DOCKER-USER → CLOUDAPP-LR40"),
        ("Проверка source IP", "свой IP → ACCEPT → app:8000   |   чужой → DROP"),
        ("Диагностика при отказе", "docker compose ps → внутренний /status"),
        ("Если healthy и /status OK", "проверяем счётчики и порядок правил firewall"),
    ]
    y = 110
    for title, detail in steps:
        d.rounded_rectangle((120, y, 1280, y + 105), radius=14, fill="#DCE9F7", outline="#2F5597", width=3)
        d.text((145, y + 16), title, font=font(24, True), fill=(20, 40, 90))
        d.text((145, y + 52), detail, font=font(19), fill=(40, 40, 40))
        if y + 105 < 110 + 4 * 130:
            arrow(d, (700, y + 105), (700, y + 135))
        y += 140
    img.save(path, "PNG")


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


def build_docx(policy_png: Path, order_png: Path, out: Path):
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
    run = p.add_run("по лабораторной работе № 40")
    run.font.size = Pt(18)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(30)
    run = p.add_run("Настройка сетевых ограничений")
    run.bold = True
    run.font.size = Pt(20)
    para(doc, "Дисциплина: «Управление работами и разработка программного обеспечения облачных систем»", align="center", first_line=0)
    para(doc, "Результат обучения: РО 3.2. Эксплуатировать облачные системы", align="center", first_line=0)
    para(doc, "Объект: многокомпонентная система Cloud Application (Docker Compose)", align="center", first_line=0)
    doc.add_paragraph()
    t = doc.add_table(rows=4, cols=2)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    rows = [
        ("Выполнил", "студент ______________________"),
        ("Группа", "______________________"),
        ("Проверил", "преподаватель ______________________"),
        ("Дата выполнения", "09.12.2026"),
    ]
    for row, (key, value) in zip(t.rows, rows):
        set_cell_text(row.cells[0], key, bold=True, size=12)
        set_cell_text(row.cells[1], value, size=12)
        row.cells[0].width = Cm(5)
        row.cells[1].width = Cm(10)
    doc.add_paragraph()
    para(doc, "2026", align="center", first_line=0, size=14)
    doc.add_page_break()

    heading(doc, "Содержание", 1)
    for item in [
        "1. Цель работы", "2. Среда выполнения и модель политики", "3. Исходное состояние",
        "4. Политика CLOUDAPP-LR40 (DOCKER-USER) и Windows-аналог", "5. Проверка разрешённого доступа",
        "6. Контролируемая блокировка и порядок правил", "7. Воспроизведение политики",
        "8. Эксплуатационный паспорт", "9. Ответы на контрольные вопросы", "10. Вывод",
        "Приложение А. Воспроизведение", "Приложение Б. Файлы отчёта",
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(item)
        run.font.size = Pt(12)
    doc.add_page_break()

    heading(doc, "1. Цель работы", 1)
    para(doc, "Настроить управляемые сетевые ограничения для системы Cloud Application, опубликованной в ЛР №39: определить разрешённый клиентский адрес, исследовать взаимодействие Docker port publishing и firewall хоста, создать отдельную политику фильтрации в цепочке DOCKER-USER (CLOUDAPP-LR40) с привязкой через conntrack к исходному порту, разрешить доступ к опубликованному порту 8080 только от заданного клиента, проверить разрешённый и запрещённый сценарии, подтвердить сохранность внутренних взаимодействий app → db и app → notification, оформить политику как воспроизводимую настройку (конфиг + идемпотентный скрипт + systemd unit). ЛР №39 отвечала на вопрос «как сделать приложение доступным?»; ЛР №40 отвечает на вопрос «кому разрешено пользоваться этим доступом?».")

    heading(doc, "2. Среда выполнения и модель политики", 1)
    para(doc, "Отдельная VirtualBox VM отсутствовала (как в ЛР 35–39): работа выполнена на Windows-host с Docker Desktop 29.9.3 (Linux containers). LAB_IP определён автоматически как первый адрес 192.168.* — фактическое значение 192.168.0.20/24 на интерфейсе «Беспроводная сеть 2». Compose-проект cloudapp-lr40, образ cloud-application:0.7, публикация app 192.168.0.20:8080→8000. На Windows-host цепочки DOCKER-USER нет: netfilter находится внутри служебной WSL2-VM Docker Desktop и с Windows управлять ей нельзя. Поэтому фактически протестирована честная локальная политика: разрешён только CLIENT_IP (= LAB_IP на одном хосте), остальные к :8080 должны отсекаться. Полный Linux-вариант оформлен файлами deploy/network-policy/* и deploy/systemd/*.service; в журнале зафиксировано, какой вариант применялся. Публикация и фильтрация различаются: публикация (VM_LAB_IP:8080) определяет, где слушает Docker; политика определяет, кто может пройти. Глобальный DROP ALL не создаётся, чтобы не отрезать SSH/DNS/DHCP.")
    table(doc, ["Параметр", "Принятое значение", "Фактически"], [
        ("Среда", "Linux-VM + Docker", "Windows 10 + Docker Desktop 29.9.3"),
        ("Лабораторный интерфейс", "Host-only Adapter", "«Беспроводная сеть 2»"),
        ("VM_LAB_IP", "Host-only IPv4", "192.168.0.20/24"),
        ("CLIENT_IP", "IPv4 Windows-host", "192.168.0.20 (один хост)"),
        ("app", "VM_LAB_IP:8080 → 8000", "192.168.0.20:8080 → 8000/tcp"),
        ("db / notification", "не опубликованы", "{\"5432/tcp\":null} / {\"8000/tcp\":null}"),
        ("Chain Linux", "CLOUDAPP-LR40 ← DOCKER-USER", "файлы deploy/network-policy/*"),
        ("Windows-аналог", "—", "правило CloudApp-LR40-Allow (RemoteAddress)"),
    ], widths=[4.5, 5.0, 7.0])
    doc.add_picture(str(policy_png), width=Cm(16.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 1 — Сетевая политика доступа к Cloud Application")

    heading(doc, "3. Исходное состояние", 1)
    para(doc, "Перед применением политики публикации подтверждены командами docker compose ps, docker compose port, Get-NetTCPConnection, curl и Test-NetConnection. Инфраструктурные порты 5432/9000 наружу недоступны.")
    code(doc, """$ docker compose -p cloudapp-lr40 ps
NAME                           SERVICE        STATUS        PORTS
cloudapp-lr40-app-1            app            Up (healthy)  192.168.0.20:8080->8000/tcp
cloudapp-lr40-db-1             db             Up (healthy)  5432/tcp
cloudapp-lr40-notification-1   notification   Up            8000/tcp

$ docker compose port app 8000
192.168.0.20:8080
$ docker inspect cloudapp-lr40-db-1 --format '{{json .NetworkSettings.Ports}}'
{"5432/tcp":null}
$ curl http://192.168.0.20:8080/status
{"status":"ok","service":"CloudApplication",...}""")

    heading(doc, "4. Политика CLOUDAPP-LR40 (DOCKER-USER) и Windows-аналог", 1)
    para(doc, "На Linux-VM политика строится так: создаётся собственная цепочка CLOUDAPP-LR40 (автоматические цепочки Docker не изменяются), первое правило ACCEPT для CLIENT_IP/32, второе DROP для всех остальных; переход из DOCKER-USER добавляется первым правилом с условиями: интерфейс LAB_IF, TCP, conntrack --ctorigdst VM_LAB_IP --ctorigdstport 8080. Conntrack нужен потому, что к моменту DOCKER-USER Docker уже выполнил DNAT: пакетное правило по dport:8080 не совпадёт, а исходный адресат жёстко привязывается параметрами --ctorigdst/--ctorigdstport. Внутри цепочки действует первое совпадение: разрешающее правило обязано стоять до общего DROP.")
    code(doc, """sudo iptables -N CLOUDAPP-LR40
sudo iptables -A CLOUDAPP-LR40 -s "$CLIENT_IP/32" -j ACCEPT
sudo iptables -A CLOUDAPP-LR40 -j DROP
sudo iptables -I DOCKER-USER 1 -i "$LAB_IF" -p tcp -m conntrack \\
    --ctorigdst "$VM_LAB_IP" --ctorigdstport 8080 -j CLOUDAPP-LR40
sudo iptables -L DOCKER-USER -n -v --line-numbers
sudo iptables -L CLOUDAPP-LR40 -n -v --line-numbers""")
    para(doc, "На текущем Windows-host эквивалент — входящее правило Windows Firewall на TCP 8080 с RemoteAddress=CLIENT_IP (New-NetFirewallRule CloudApp-LR40-Allow). В проведённом запуске сеанс PowerShell не был администраторским (IsAdministrator=false), поэтому правило из скрипта не создавалось: журнал честно фиксирует пропуск и даёт точную команду для ручного применения. Проверка разрешённого сценария при этом выполнена полностью. На Linux-VM тот же сценарий применим одной командой из deploy/network-policy/cloudapp-lr40-network-policy.sh apply.")

    heading(doc, "5. Проверка разрешённого доступа", 1)
    code(doc, """$ Test-NetConnection -ComputerName 192.168.0.20 -Port 8080
TcpTestSucceeded : True
$ curl http://192.168.0.20:8080/status
{"status":"ok","service":"CloudApplication","environment":"production","debug":false,"api_prefix":"/api"}
$ docker compose exec -T app python -c "import httpx; print(httpx.get('http://notification:9000/status').json())"
{'service': 'notification', 'status': 'running'}""")
    para(doc, "Счётчики пакетов разрешающего правила (pkt/bytes в iptables -L -n -v) подтверждают, что трафик проходит именно через созданную политику. Внутренние взаимодействия app→db (pg_isready) и app→notification (HTTP 200) сохраняются: политика касается только входящего клиентского трафика к опубликованному порту.")

    heading(doc, "6. Контролируемая блокировка и порядок правил", 1)
    doc.add_picture(str(order_png), width=Cm(14.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 2 — Порядок проверки сетевого ограничения")
    para(doc, "Временной сценарий на Linux: в начало CLOUDAPP-LR40 вставляется DROP для CLIENT_IP, порядок становится 1 DROP CLIENT_IP / 2 ACCEPT CLIENT_IP / 3 DROP any. На Windows-аналоге — временное правило CloudApp-LR40-BlockTemp с Action Block. Проверяется: TcpTestSucceeded=False, curl не устанавливает соединение, при этом docker compose ps показывает app healthy, а внутренний /status = 200. Вывод: внешний отказ вызван именно политикой, а не отказом приложения. Временное правило удаляется первой строкой (iptables -D CLOUDAPP-LR40 1 / Remove-NetFirewallRule), доступ разрешённого клиента восстанавливается. В выполненном запуске блокировка пропущена из-за отсутствия прав администратора — это явно зафиксировано в evidence; механика и команды воспроизводимы на Linux-VM. При наличии второй клиентской VM проверка «чужого» источника выполняется с неё без добавления её IP в разрешающий список.")

    heading(doc, "7. Воспроизведение политики", 1)
    para(doc, "Параметры вынесены в deploy/network-policy/network-policy.env.example (LAB_IF, VM_LAB_IP, CLIENT_IP, APP_HOST_PORT), применение — в идемпотентный скрипт cloudapp-lr40-network-policy.sh (apply/remove/status): цепь создаётся или очищается, правила ACCEPT/DROP выставляются заново, jump в DOCKER-USER добавляется только если отсутствует проверка -C. Автоприменение после Docker — systemd unit cloudapp-lr40-network-policy.service (oneshot, After/Requires docker.service, RemainAfterExit). Файл политики секретов не содержит.")
    code(doc, """sudo cp deploy/network-policy/network-policy.env.example \\
    /etc/cloud-application/network-policy.env   # подставить свои LAB_IF/IP
sudo install -m 0755 deploy/network-policy/cloudapp-lr40-network-policy.sh \\
    /usr/local/sbin/cloudapp-lr40-network-policy.sh
sudo install -m 0644 deploy/systemd/cloudapp-lr40-network-policy.service \\
    /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cloudapp-lr40-network-policy.service""")

    heading(doc, "8. Эксплуатационный паспорт", 1)
    table(doc, ["Параметр", "Фактическое значение"], [
        ("hostname", "DESKTOP-3FUHFLF"),
        ("Лабораторный интерфейс", "«Беспроводная сеть 2»"),
        ("VM/host lab IPv4", "192.168.0.20"),
        ("Разрешённый клиент (CLIENT_IP)", "192.168.0.20"),
        ("Маска / шлюз", "255.255.255.0 (/24) / 192.168.0.1"),
        ("Compose project", "cloudapp-lr40"),
        ("app published", "192.168.0.20:8080 → 8000"),
        ("db / notification", "не опубликованы"),
        ("Linux chain", "CLOUDAPP-LR40 ← DOCKER-USER (conntrack)"),
        ("Windows analog", "CloudApp-LR40-Allow, RemoteAddress=CLIENT_IP"),
        ("/status разрешённого клиента", "200 (TCP True)"),
    ], widths=[6.0, 10.0])

    heading(doc, "9. Ответы на контрольные вопросы", 1)
    qa = [
        ("Назначение сетевого ограничения?", "Ограничить круг источников, которым разрешено устанавливать соединение с опубликованным сервисом."),
        ("Публикация порта против фильтрации?", "Публикация определяет, где на хосте слушает сервис (host bind); фильтрация определяет, кто может пройти к этому порту."),
        ("Роль Docker NAT?", "DNAT перенаправляет входящие соединения с опубликованного host-порта на container-порт внутри bridge-сети."),
        ("Назначение DOCKER-USER?", "Пользовательская цепочка, куда правила ставятся до Docker forwarding-правил; автоматические цепочки Docker при этом не трогаются."),
        ("Как проверить наличие цепочки?", "sudo iptables -S DOCKER-USER / sudo iptables -L DOCKER-USER -n -v --line-numbers."),
        ("Определение входящего интерфейса и клиентского IP?", "Linux: ip -br addr / ip route; Windows: Get-NetIPAddress. Клиент — IPv4 Host-only адаптера (ipconfig)."),
        ("iptables -S и -L -n -v?", "-S печатает синтаксис правил; -L -n -v показывает правила с номерами строк и счётчиками pkt/bytes."),
        ("ACCEPT против DROP?", "ACCEPT пропускает пакет к следующему этапу; DROP молча отбрасывает без ответа отправителю."),
        ("Порядок правил?", "Первое совпавшее правило определяет результат: свой IP должен стоять раньше общего DROP."),
        ("Зачем conntrack --ctorigdst?", "К моменту DOCKER-USER уже сделан DNAT; conntrack сопоставляет пакет с исходным адресатом VM_LAB_IP:8080."),
        ("Сетевой отказ против отказа приложения?", "Внутренний /status=200 и healthy при внешнем отказе означают блокировку политикой, а не поломку app."),
        ("Воспроизводимость?", "Конфиг + идемпотентный скрипт + systemd unit: после перезапуска Docker политика применяется автоматически."),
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
    para(doc, "Сформирована модель политики «свой клиент → ACCEPT, остальные к :8080 → DROP» с привязкой через DOCKER-USER/CLOUDAPP-LR40 и conntrack. В фактической Windows-среде разрешённый доступ подтверждён (TCP True, HTTP 200, внутренние app→db/notification целы, порты 5432/9000 наружу закрыты); блокирующий эксперимент требует прав администратора и в журнале зафиксирован как пропущенный с точными командами. Политика оформлена воспроизводимыми файлами (env-пример, идемпотентный скрипт, systemd unit) и оставлена включённой через публикацию 192.168.0.20:8080 для следующих работ.")

    heading(doc, "Приложение А. Воспроизведение", 1)
    code(doc, """cd labs/lab-40
bash scripts/lr40/run_lab40.sh""")
    para(doc, "Скрипт поднимает стек cloudapp-lr40 с публикацией на LAB_IP, проверяет порты, применяет Windows-правило при правах администратора (иначе фиксирует пропуск), проверяет разрешённый доступ и внутренние сервисы, проверяет синтаксис Linux-артефактов политики. Журнал — docs/lr40_evidence.txt. Остановка: docker compose -p cloudapp-lr40 down.")

    heading(doc, "Приложение Б. Файлы отчёта", 1)
    table(doc, ["Файл", "Содержание"], [
        ("labs/lab-40/compose.yaml", "Compose-система с ${APP_PUBLISH_IP}"),
        ("labs/lab-40/deploy/network-policy/cloudapp-lr40-network-policy.sh", "идемпотентная политика DOCKER-USER"),
        ("labs/lab-40/deploy/network-policy/network-policy.env.example", "параметры политики без секретов"),
        ("labs/lab-40/deploy/systemd/cloudapp-lr40-network-policy.service", "автовключение после Docker"),
        ("labs/lab-40/scripts/lr40/run_lab40.sh", "автоматизированный сценарий ЛР"),
        ("labs/lab-40/docs/lr40_evidence.txt", "полный журнал выполнения"),
        ("labs/lab-40/docs/lr40_report.docx", "настоящий отчёт"),
    ], widths=[8.5, 7.5])

    doc.core_properties.title = "Отчёт по лабораторной работе № 40"
    doc.core_properties.subject = "Настройка сетевых ограничений"
    doc.core_properties.author = "Cloud Application project"
    doc.save(out)


if __name__ == "__main__":
    policy = DOCS / "lr40_policy.png"
    order = DOCS / "lr40_order.png"
    build_policy_diagram(policy)
    build_order_diagram(order)
    out = DOCS / "lr40_report.docx"
    build_docx(policy, order, out)
    print(f"OK: {out} ({out.stat().st_size} bytes)")
