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


def para(
    doc,
    text,
    bold=False,
    italic=False,
    size=12,
    align="justify",
    space_after=6,
    first_line=1.25,
):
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


def build_chain_diagram(path: Path, title: str, boxes, edges, note: str):
    img = Image.new("RGB", (1700, 760), "white")
    d = ImageDraw.Draw(img)
    d.text((40, 24), title, font=font(26, True), fill=(10, 10, 10))
    for rect, text, fill, outline in boxes:
        box(d, rect, text, fill, outline)
    for a, b, label in edges:
        arrow(d, a, b, label)
    d.text((40, 640), note, font=font(19), fill=(90, 90, 90))
    img.save(path, "PNG")


def build_arch_diagram(path: Path):
    build_chain_diagram(
        path,
        "Рисунок 1. Сетевая защита после ЛР 42/43",
        [
            (
                (40, 170, 330, 330),
                "Windows-клиент\nразрешённый IP",
                "#DCE9F7",
                "#2F5597",
            ),
            (
                (430, 160, 760, 340),
                "UFW (Linux-VM)\nallow свой выше\ndeny остальных",
                "#FCE4EC",
                "#C00000",
            ),
            (
                (860, 160, 1190, 340),
                "Nginx :80/:443\nVM_LAB_IP only\nlr43-access-check",
                "#E2F0D9",
                "#548235",
            ),
            (
                (1290, 170, 1600, 330),
                "app:8000\nloopback\n127.0.0.1:8080",
                "#FFF2CC",
                "#BF9000",
            ),
        ],
        [
            ((330, 250), (430, 250), "TCP"),
            ((760, 250), (860, 250), "80/443"),
            ((1190, 250), (1290, 250), "proxy"),
        ],
        "Внутренние db:5432 и notification:9000 портов наружу не имеют; HTTPS шифрует клиент<->Nginx, дальше - HTTP внутри.",
    )


def build_levels_diagram(path: Path):
    img = Image.new("RGB", (1400, 700), "white")
    d = ImageDraw.Draw(img)
    d.text(
        (40, 24),
        "Рисунок 2. Уровни отказа: сеть / Nginx / приложение",
        font=font(25, True),
        fill=(10, 10, 10),
    )
    rows = [
        ("UFW блокирует TCP", "TcpTestSucceeded=False, в access.log HTTP-записи нет"),
        ("Nginx allow/deny (403)", "TCP/TLS True, /status 200, ресурс 403"),
        (
            "Приложение недоступно (502)",
            "TCP True, Nginx 502 Bad Gateway при мёртвом app",
        ),
    ]
    y = 110
    for title, detail in rows:
        d.rounded_rectangle(
            (120, y, 1280, y + 105),
            radius=14,
            fill="#DCE9F7",
            outline="#2F5597",
            width=3,
        )
        d.text((145, y + 16), title, font=font(24, True), fill=(20, 40, 90))
        d.text((145, y + 52), detail, font=font(19), fill=(40, 40, 40))
        if y + 105 < 110 + 3 * 130:
            arrow(d, (700, y + 105), (700, y + 135))
        y += 140
    img.save(path, "PNG")


def build_docx(arch_png: Path, levels_png: Path, out: Path):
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
    r = p.add_run("ОТЧЁТ")
    r.bold = True
    r.font.size = Pt(30)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("по лабораторной работе № 43")
    r.font.size = Pt(18)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(30)
    r = p.add_run("Настройка сетевых ограничений")
    r.bold = True
    r.font.size = Pt(20)
    para(
        doc,
        "Дисциплина: «Управление работами и разработка программного обеспечения облачных систем»",
        align="center",
        first_line=0,
    )
    para(
        doc,
        "Результат обучения: РО 3.2. Эксплуатировать облачные системы",
        align="center",
        first_line=0,
    )
    para(
        doc,
        "Объект: Cloud Application после reverse proxy и HTTPS (ЛР 42)",
        align="center",
        first_line=0,
    )
    doc.add_paragraph()
    t = doc.add_table(rows=4, cols=2)
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for row, (k, v) in zip(
        t.rows,
        [
            ("Выполнил", "студент ______________________"),
            ("Группа", "______________________"),
            ("Проверил", "преподаватель ______________________"),
            ("Дата выполнения", "09.12.2026"),
        ],
    ):
        set_cell_text(row.cells[0], k, bold=True, size=12)
        set_cell_text(row.cells[1], v, size=12)
        row.cells[0].width = Cm(5)
        row.cells[1].width = Cm(10)
    doc.add_paragraph()
    para(doc, "2026", align="center", first_line=0, size=14)
    doc.add_page_break()

    heading(doc, "Содержание", 1)
    for item in [
        "1. Цель работы",
        "2. Среда и исходная архитектура",
        "3. Политика UFW (Linux-VM)",
        "4. Ограничение на уровне Nginx",
        "5. Журналы и диагностика уровней отказа",
        "6. Эксплуатационный паспорт",
        "7. Ответы на контрольные вопросы",
        "8. Вывод",
        "Приложение А. Воспроизведение",
        "Приложение Б. Файлы отчёта",
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(item)
        run.font.size = Pt(12)
    doc.add_page_break()

    heading(doc, "1. Цель работы", 1)
    para(
        doc,
        "Сформировать навыки настройки сетевых ограничений облачного приложения поверх архитектуры ЛР №42 (reverse proxy + HTTPS): определить внешние и внутренние точки доступа, IP разрешённого клиента, исследовать и настроить межсетевой экран Linux (UFW) для портов 80/443, проверить разрешённые и запрещённые сценарии, применить дополнительное ограничение на уровне Nginx (allow/deny к отдельному ресурсу), научиться различать сетевую блокировку, прикладной запрет и отказ компонента, оформить воспроизводимую конфигурацию сетевой защиты.",
    )
    heading(doc, "2. Среда и исходная архитектура", 1)
    para(
        doc,
        "После ЛР №42 приложение доступно по https://cloudapp.test: Nginx принимает :80 (301) и :443 (TLS), app публикуется только на 127.0.0.1:8080, db/notification портов наружу не имеют. HTTPS обеспечивает шифрование и проверку подлинности сервера, но не определяет, кому разрешено соединение. В фактической среде (Windows-host + Docker Desktop, LAB_IP 192.168.0.20) хостового Linux/UFW нет: сетевая часть проверена публикацией Nginx только на loopback, прикладная — полностью; UFW оформлен файлами для Linux-VM. Это отклонение зафиксировано в журнале.",
    )
    doc.add_picture(str(arch_png), width=Cm(16.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 1 — Сетевая защита Cloud Application")
    table(
        doc,
        ["Параметр", "Значение"],
        [
            (
                "VM_LAB_IP / CLIENT_IP",
                "192.168.0.20 / 192.168.0.20 (один хост; на VM — Host-only адреса)",
            ),
            ("Внешние точки", "Nginx :80 (301 → HTTPS), :443 (TLS)"),
            (
                "Внутренние точки",
                "app:8000 (127.0.0.1:8080 host), db:5432, notification:9000 — без host-портов",
            ),
            ("Проверка чужих портов", "8080/5432/9000 по сетевому адресу: False"),
        ],
        widths=[6.0, 10.0],
    )
    heading(doc, "3. Политика UFW (Linux-VM)", 1)
    para(
        doc,
        "На Linux-VM Nginx дополнительно ограничивается адресами listen VM_LAB_IP:80 и VM_LAB_IP:443 ssl (бэкап cloudapp.lr43.bak, nginx -t, reload). Правила UFW строятся безопасно: перед включением сохраняется SSH-доступ и бэкап /etc/ufw; блокирующие deny для 80/443 добавляются первыми, разрешающие allow для CLIENT_IP вставляются выше (ufw insert 1), поэтому первое совпадение для своего клиента — ALLOW. Скрипт deploy/network-policy/cloudapp-lr43-network-policy.sh идемпотентен (apply/remove/status), не включает выключенный firewall сам и не трогает SSH. В текущем Windows-запуске смена правил пропущена без прав администратора и зафиксирована в evidence с точными командами.",
    )
    code(
        doc,
        """sudo ufw insert 1 deny in on "$LAB_IF" from any to "$VM_LAB_IP" port 80 proto tcp comment 'LR43 deny HTTP others'
sudo ufw insert 1 deny in on "$LAB_IF" from any to "$VM_LAB_IP" port 443 proto tcp comment 'LR43 deny HTTPS others'
sudo ufw insert 1 allow in on "$LAB_IF" from "$CLIENT_IP" to "$VM_LAB_IP" port 80 proto tcp comment 'LR43 allow HTTP client'
sudo ufw insert 1 allow in on "$LAB_IF" from "$CLIENT_IP" to "$VM_LAB_IP" port 443 proto tcp comment 'LR43 allow HTTPS client'
sudo ufw status numbered""",
    )
    heading(doc, "4. Ограничение на уровне Nginx", 1)
    para(
        doc,
        "Отдельный ресурс /lr43-access-check обрабатывается самим Nginx (alias на www/access-check.txt, default_type text/plain) без изменения кода приложения. Директивы проверяются до первого совпадения: allow разрешённого IP → 200 «access granted», deny all → 403. Эксперимент выполнен полностью: 200 (allow) → временный deny-only + reload → 403 при TcpTestSucceeded=True и живом /status=200 → восстановленный allow → снова 200. В Windows-контейнере клиент виден как шлюз Docker-сети 172.19.0.1, поэтому в конфиге обе записи: CLIENT_IP для Linux-VM и шлюз для локальной среды.",
    )
    code(
        doc,
        """location = /lr43-access-check {
    allow 192.168.0.20;   # Linux-VM: CLIENT_IP
    allow 172.19.0.1;     # Windows/Docker publish: шлюз
    deny all;
    alias /var/www/cloudapp-lr43/access-check.txt;
    default_type text/plain;
}
# факт: access-check=200, denied-check=403, status-still=200, restored-check=200""",
    )
    heading(doc, "5. Журналы и диагностика уровней отказа", 1)
    doc.add_picture(str(levels_png), width=Cm(14.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 2 — Уровни отказа и их признаки")
    para(
        doc,
        "Журнал Nginx (cloudapp.access.log/error.log) показывает 200 и 403 для /lr43-access-check и «access forbidden by rule» в error.log при deny — запрос дошёл до прикладного уровня. При UFW-блокировке нового TCP-соединения HTTP-запроса нет и в access.log записи не будет; события видны в journalctl -k / /var/log/ufw.log ([UFW BLOCK] SRC/DST/DPT). Третий уровень — 502 Bad Gateway при остановленном приложении (исследован в ЛР 42). Внутренние компоненты после всех экспериментов целы: pg_isready accepting, notification running, /status 200.",
    )
    heading(doc, "6. Эксплуатационный паспорт", 1)
    table(
        doc,
        ["Параметр", "Факт"],
        [
            ("hostname / LAB_IP", "DESKTOP-3FUHFLF / 192.168.0.20"),
            (
                "Внешний вход",
                "Nginx :80→301, :443 TLS; прямой 8080/5432/9000 недоступен",
            ),
            (
                "UFW (Linux-VM)",
                "allow CLIENT_IP:80/443 выше deny any; скрипт deploy/network-policy/*",
            ),
            (
                "Nginx-ресурс",
                "/lr43-access-check: allow→200, deny→403 (восстановлен allow)",
            ),
            ("HTTPS /status", "200"),
        ],
        widths=[6.0, 10.0],
    )
    heading(doc, "7. Ответы на контрольные вопросы", 1)
    qa = [
        (
            "HTTPS защищает от всех угроз?",
            "Нет: шифрует канал и удостоверяет сервер, но не решает, каким IP разрешено соединение; нужны firewall и аутентификация.",
        ),
        (
            "allow против deny по умолчанию?",
            "Безопаснее default deny с точечными allow: всё неразрешённое отсекается, а не пропускается.",
        ),
        (
            "deny против reject?",
            "deny молча отбрасывает; reject отвечает отказом — deny хуже для диагностики снаружи, но скрывает службу.",
        ),
        (
            "Зачем insert 1?",
            "UFW применяет первое совпадение: разрешающее правило клиента должно быть выше общего deny.",
        ),
        (
            "UFW и Docker-порты?",
            "Обычное правило UFW может не сработать для опубликованных Docker-портов (Docker правит свои цепочки) — для app-порта нужен DOCKER-USER (ЛР 40), для хостового Nginx применим UFW.",
        ),
        (
            "403 против 502?",
            "403 — Nginx запретил ресурс по allow/deny (приложение живо); 502 — прокси не достучался до приложения.",
        ),
        (
            "Что дают SRC/DST/DPT в UFW-логе?",
            "Адреса источника/назначения и порт назначения заблокированного пакета.",
        ),
        (
            "Фильтрация по IP заменяет авторизацию?",
            "Нет: IP — сетевой уровень; пользователь проходит ещё аутентификацию и права в приложении.",
        ),
    ]
    for i, (q, a) in enumerate(qa, 1):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.1
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        r1 = p.add_run(f"{i}. {q} ")
        r1.bold = True
        r1.font.size = Pt(11)
        r2 = p.add_run(a)
        r2.font.size = Pt(11)
    heading(doc, "8. Вывод", 1)
    para(
        doc,
        "Поверх HTTPS-прокси ЛР 42 применена двухслойная защита: на Linux-VM — UFW (VM_LAB_IP:80/443 только для CLIENT_IP, allow выше deny), на уровне Nginx — allow/deny к диагностическому ресурсу. Экспериментально подтверждены разрешённый доступ (200), прикладной запрет (403 при живом /status) и сохранение внутренних сервисов; временная сетевая блокировка без прав администратора честно зафиксирована с воспроизводимыми командами. Политика оставлена включённой для ЛР 44.",
    )
    heading(doc, "Приложение А. Воспроизведение", 1)
    code(doc, "cd labs/lab-43\nbash scripts/lr43/run_lab43.sh")
    para(
        doc,
        "Журнал — docs/lr43_evidence.txt. На Linux-VM дополнительно: правка listen на VM_LAB_IP, sudo ufw logging low, journalctl -k | grep UFW.",
    )
    heading(doc, "Приложение Б. Файлы отчёта", 1)
    table(
        doc,
        ["Файл", "Содержание"],
        [
            (
                "labs/lab-43/deploy/network-policy/cloudapp-lr43-network-policy.sh",
                "идемпотентная политика UFW",
            ),
            (
                "labs/lab-43/deploy/network-policy/network-policy-lr43.env.example",
                "LAB_IF/VM_LAB_IP/CLIENT_IP",
            ),
            (
                "labs/lab-43/deploy/nginx/cloudapp.https.conf",
                "Nginx с /lr43-access-check",
            ),
            ("labs/lab-43/www/access-check.txt", "тело диагностического ресурса"),
            ("labs/lab-43/scripts/lr43/run_lab43.sh", "автоматизированный сценарий ЛР"),
            ("labs/lab-43/docs/lr43_evidence.txt", "полный журнал выполнения"),
            ("labs/lab-43/docs/lr43_report.docx", "настоящий отчёт"),
        ],
        widths=[8.5, 7.5],
    )
    doc.core_properties.title = "Отчёт по лабораторной работе № 43"
    doc.core_properties.subject = "Настройка сетевых ограничений"
    doc.core_properties.author = "Cloud Application project"
    doc.save(out)


if __name__ == "__main__":
    arch = DOCS / "lr43_arch.png"
    levels = DOCS / "lr43_levels.png"
    build_arch_diagram(arch)
    build_levels_diagram(levels)
    out = DOCS / "lr43_report.docx"
    build_docx(arch, levels, out)
    print(f"OK: {out} ({out.stat().st_size} bytes)")
