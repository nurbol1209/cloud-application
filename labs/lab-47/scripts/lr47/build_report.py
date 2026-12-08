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


def build_exec_diagram(path: Path):
    img = Image.new("RGB", (1500, 680), "white")
    d = ImageDraw.Draw(img)
    d.text(
        (40, 24),
        "Рисунок 1. Выполнение тестов и фиксация результата (ЛР 47)",
        font=font(25, True),
        fill=(10, 10, 10),
    )
    steps = [
        ("Предусловия", "стенд, CA, токен admin; viewer для 403"),
        ("Запрос", "код + тело + результат операции (GET после POST)"),
        ("Статус", "PASS / FAIL / BLOCKED / NOT RUN; дефект - defects.md"),
        ("Очистка", "учебные записи удалены через API"),
    ]
    x = 40
    for title, detail in steps:
        d.rounded_rectangle(
            (x, 160, x + 330, 340),
            radius=14,
            fill="#DCE9F7",
            outline="#2F5597",
            width=3,
        )
        d.text((x + 20, 185), title, font=font(23, True), fill=(20, 40, 90))
        words = detail.split()
        lines, cur = [], ""
        for w in words:
            if len(cur) + len(w) > 34:
                lines.append(cur)
                cur = w
            else:
                cur = (cur + " " + w).strip()
        if cur:
            lines.append(cur)
        yy = 230
        for ln in lines[:4]:
            d.text((x + 20, yy), ln, font=font(18), fill=(40, 40, 40))
            yy += 26
        if x + 330 < 40 + 4 * 360:
            arrow(d, (x + 330, 250), (x + 365, 250))
        x += 365
    d.text(
        (40, 420),
        "Итог: TC-001..TC-008 PASS 8/8; TC-009/TC-010 и viewer-403 (СРСП) - PASS. Дефектов нет.",
        font=font(19, True),
        fill=(192, 0, 0),
    )
    img.save(path, "PNG")


def build_docx(exec_png: Path, out: Path):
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
    r = p.add_run("по лабораторной работе № 47")
    r.font.size = Pt(18)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(30)
    r = p.add_run("Функциональное и API-тестирование")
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
        "Объект: Cloud Application по документации ЛР 46 (фактический Services API)",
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
        "2. Окружение и предусловия",
        "3. Функциональные проверки TC-001..TC-005",
        "4. Отрицательные проверки TC-006..TC-008 и СРСП",
        "5. Протокол и дефекты",
        "6. Ответы на контрольные вопросы",
        "7. Вывод",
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
        "Выполнить вручную разработанные в ЛР 46 тестовые случаи на учебном стенде: функциональные проверки доступности и работы с данными, API-проверки корректных, некорректных и граничных данных, проверку защищённого ресурса без токена, оформление результатов и регистрацию дефектов. Успешный HTTP-код сам по себе недостаточен — проверяются тело ответа и результат операции (чтение после создания, отсутствие записи после ошибочных запросов).",
    )
    heading(doc, "2. Окружение и предусловия", 1)
    doc.add_picture(str(exec_png), width=Cm(16.0))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 1 — Выполнение тестов и фиксация результата")
    para(
        doc,
        "Стенд https://cloudapp.test (Nginx + учебный CA, без -k); маршруты сверены с OpenAPI: Users API отсутствует, TC-004…TC-007 выполняются через Services API с сохранением ID. Подготовлены учебные записи: lr47admin (administrator, services.read/write) для записи тестов и lr47viewer (viewer) для проверки 403; пароли и токены в отчёты не включаются. В начале работ у app рассинхронизировался секрет пароля БД (500 на записи при живом /status) — это особенность окружения, устранена синхронизацией пароля роли с файлом секрета до прогона (см. defects.md), а не дефект бизнес-логики.",
    )
    heading(doc, "3. Функциональные проверки TC-001..TC-005", 1)
    code(
        doc,
        """TC-001: PASS expected=200 status=ok actual=200 ok
TC-002: PASS expected=https 200 без -k actual=scheme=https code=200
TC-003a: PASS /docs 200 swagger-ui
TC-003b: PASS /openapi.json 200 + /status path
TC-005: PASS expected=201+id actual=201 id=4   # TD-01 LR47 Test Service
TC-004: PASS expected=200 actual=200 name='LR47 Test Service'""",
    )
    para(
        doc,
        "Создание подтверждено не только кодом 201, но и последующим GET с совпадением полей. TC-003 пройден обеими под-проверками (Swagger UI HTML и OpenAPI JSON).",
    )
    heading(doc, "4. Отрицательные проверки TC-006..TC-008 и СРСП", 1)
    code(
        doc,
        """TC-006: PASS expected=404 actual=404 id=999999  # id предварительно отсутствовал в списке
TC-007/TD-02: PASS 422 (name=1)        TC-007/TD-03: PASS 422 (нет status)
TC-007/TD-04: PASS 422 (status=paused) TC-007/TD-06: PASS 422 (name=101)
TC-007/TD-05: PASS 201 (name=2, граница) -> TC-007: PASS
TC-008: PASS expected=401+detail actual=401    # GET /auth/me без Authorization
TC-009: PASS фильтр status=running (200, только running)
TC-010: PASS del=200 get=404                   # DELETE учебной записи
viewer POST /services: 403                     # СРСП: аутентифицирован, но без права записи""",
    )
    para(
        doc,
        "Ожидаемые 404/422/401 — PASS, а не дефекты: контрактом предусмотрены именно эти отказы, нежелательных записей ошибочные запросы не создали (проверено составом после каждого варианта). Различие 401 (нет аутентификации) и 403 (нет разрешения у viewer) подтверждено раздельно.",
    )
    heading(doc, "5. Протокол и дефекты", 1)
    table(
        doc,
        ["Группа", "Итог"],
        [
            (
                "TC-001..TC-008 (по TC, TC-003/TC-007 без двойного учёта)",
                "PASS 8/8 (100% среди завершённых)",
            ),
            ("TC-009, TC-010 (СРСП из ЛР 46)", "PASS / PASS"),
            ("403 viewer (СРСП)", "PASS (403 как ожидается)"),
            ("FAIL / BLOCKED / NOT RUN в итоговом прогоне", "0 / 0 / 0"),
            (
                "Дефекты",
                "не обнаружены; defects.md фиксирует рассинхронизацию секрета окружения",
            ),
        ],
        widths=[8.5, 7.5],
    )
    para(
        doc,
        "Учебные сервисы удалены через API (остались исходные 3 записи); /status после работ — 200. Полный протокол — docs/testing/test-results.md, сырой вывод — docs/lr47_evidence.txt.",
    )
    heading(doc, "6. Ответы на контрольные вопросы", 1)
    qa = [
        (
            "Функциональное против API-тестирования?",
            "Функциональное проверяет поведение по требованиям; API — то же на уровне HTTP-кодов, тел и побочных эффектов.",
        ),
        (
            "Проверки кода достаточно?",
            "Нет: нужны тело ответа и результат операции в данных.",
        ),
        (
            "404/422/401 без дефекта?",
            "Ожидаемый отказ по контракту — PASS; дефект — несоответствие ожидаемому результату.",
        ),
        (
            "401 против 403?",
            "401 — нет аутентификации; 403 — аутентификация есть, права нет (viewer).",
        ),
        (
            "Что считать FAIL?",
            "Повторённое несоответствие факту после проверки предусловий; тогда заводится defects.md.",
        ),
        (
            "Почему только учебные данные?",
            "Записи помечены и удаляемы; рабочие данные и прод таким тестам недоступны.",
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
    heading(doc, "7. Вывод", 1)
    para(
        doc,
        "Все восемь базовых тестовых случаев (с вариантами TD) и оба СРСП-дополнения пройдены: доступность и TLS, CRUD, валидация и границы, отказы 404/401/403 — в соответствии с контрактом фактического Services API. Дефектов приложения не обнаружено; единственная находка — рассинхронизация секрета БД в окружении, устранённая до тестов. Материалы готовы к автоматизации в ЛР 48.",
    )
    heading(doc, "Приложение А. Воспроизведение", 1)
    code(
        doc,
        "export LR47_USERNAME=lr47admin LR47_PASSWORD=... CLOUDAPP_CA=labs/lab-42/deploy/nginx/tls/ca.crt\npython3 labs/lab-47/scripts/lr47/run_lab47.py",
    )
    para(
        doc,
        "Требуется httpx (есть в корневом .venv). Журнал предыдущего прогона — docs/lr47_evidence.txt.",
    )
    heading(doc, "Приложение Б. Файлы отчёта", 1)
    table(
        doc,
        ["Файл", "Содержание"],
        [
            ("labs/lab-47/scripts/lr47/run_lab47.py", "выполнение TC-001..TC-010"),
            ("labs/lab-47/docs/testing/test-results.md", "протокол PASS/FAIL"),
            ("labs/lab-47/docs/testing/defects.md", "дефекты: не обнаружены"),
            ("labs/lab-47/docs/lr47_evidence.txt", "сырой вывод прогона"),
            ("labs/lab-47/docs/lr47_report.docx", "настоящий отчёт"),
        ],
        widths=[8.5, 7.5],
    )
    doc.core_properties.title = "Отчёт по лабораторной работе № 47"
    doc.core_properties.subject = "Функциональное и API-тестирование"
    doc.core_properties.author = "Cloud Application project"
    doc.save(out)


if __name__ == "__main__":
    ex = DOCS / "lr47_exec.png"
    build_exec_diagram(ex)
    out = DOCS / "lr47_report.docx"
    build_docx(ex, out)
    print(f"OK: {out} ({out.stat().st_size} bytes)")
