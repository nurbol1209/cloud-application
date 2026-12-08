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


def build_plan_diagram(path: Path):
    img = Image.new("RGB", (1500, 640), "white")
    d = ImageDraw.Draw(img)
    d.text(
        (40, 24),
        "Рисунок 1. Объекты и этапы тестирования (ЛР 46)",
        font=font(25, True),
        fill=(10, 10, 10),
    )
    steps = [
        ("Объекты", "FastAPI / PostgreSQL / Notification / Nginx / backup"),
        ("План и требования", "REQ-01..REQ-08 (+REQ-09 СРСП)"),
        ("Test Cases + данные", "TC-001..TC-010, TD-01..TD-06"),
        (
            "Проба -> ЛР 47/48",
            "TC-001/006 сейчас; остальное - выполнение и автоматизация",
        ),
    ]
    x = 40
    for title, detail in steps:
        d.rounded_rectangle(
            (x, 150, x + 330, 330),
            radius=14,
            fill="#DCE9F7",
            outline="#2F5597",
            width=3,
        )
        d.text((x + 20, 175), title, font=font(23, True), fill=(20, 40, 90))
        # перенос вручную по словам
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
        yy = 220
        for ln in lines[:4]:
            d.text((x + 20, yy), ln, font=font(18), fill=(40, 40, 40))
            yy += 26
        if x + 330 < 40 + 4 * 360:
            arrow(d, (x + 330, 240), (x + 365, 240))
        x += 365
    d.text(
        (40, 400),
        "Критерий: ожидаемый код и тело зафиксированы до запуска; статус PASS/FAIL/BLOCKED/NOT RUN.",
        font=font(19),
        fill=(90, 90, 90),
    )
    img.save(path, "PNG")


def build_docx(plan_png: Path, out: Path):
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
    r = p.add_run("по лабораторной работе № 46")
    r.font.size = Pt(18)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(30)
    r = p.add_run("Разработка плана и сценариев тестирования")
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
        "Объект: система Cloud Application (объекты тестирования определены в плане)",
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
        "2. План тестирования и требования",
        "3. Тестовые случаи TC-001..TC-010",
        "4. Входные данные TD-01..TD-06",
        "5. Пробные проверки и матрица покрытия",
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
        "Сформировать навыки планирования тестирования облачных систем: определить объекты и цели, разработать план и перечень проверяемых требований, преобразовать требования в конкретные тестовые случаи (Test Case) с предусловиями, действиями, входными данными и однозначными ожидаемыми результатами, подготовить наборы корректных/некорректных/граничных данных методами классов эквивалентности и анализа границ, выполнить две пробные проверки и подготовить документацию для функционального тестирования (ЛР 47) и автоматизации (ЛР 48). Ранее в ЛР 45 элементы PASS/FAIL уже применялись к копиям — теперь подход распространён на приложение целиком.",
    )
    heading(doc, "2. План тестирования и требования", 1)
    doc.add_picture(str(plan_png), width=Cm(16.0))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 1 — Объекты и этапы организации тестирования")
    para(
        doc,
        "Стенд: https://cloudapp.test через Nginx с учебным CA (без -k). Фактические маршруты сверены с OpenAPI: Users API отсутствует, поэтому операции с данными выполняются через Services API с сохранением идентификаторов TC (как разрешает задание ЛР 47). Модель ServiceCreate: name 2–100, type 2–50, status running/maintenance/stopped; создание 201, валидация 422, отсутствие 404, без токена 401.",
    )
    table(
        doc,
        ["ID", "Требование", "Проверка"],
        [
            ("REQ-01", "GET /status = 200 status=ok", "TC-001"),
            ("REQ-02", "HTTPS по CA без -k, схема https", "TC-002"),
            ("REQ-03", "/docs и /openapi.json содержат /status", "TC-003"),
            ("REQ-04", "GET /services/{id} существующего = 200", "TC-004"),
            ("REQ-05", "POST /services TD-01 = 201, читается GET", "TC-005"),
            ("REQ-06", "GET отсутствующего id = 404 (ожидаемый отказ)", "TC-006"),
            ("REQ-07", "POST невалидных TD = 422, записей нет", "TC-007"),
            ("REQ-08", "GET /auth/me без токена = 401+detail", "TC-008"),
            (
                "REQ-09 (СРСП)",
                "Фильтр status=running; DELETE учебной записи",
                "TC-009/TC-010",
            ),
        ],
        widths=[3.2, 7.3, 5.5],
    )
    heading(doc, "3. Тестовые случаи TC-001..TC-010", 1)
    para(
        doc,
        "Каждый случай содержит предусловия, действия, данные и ожидаемый результат, зафиксированный до запуска. Положительные случаи (TC-001…TC-005) проверяют допустимые данные; отрицательные (TC-006…TC-008) — корректный отказ: 404/422/401 здесь означают PASS, а не дефект, если соответствуют контракту. TC-003 разделён на две под-проверки (Swagger UI и OpenAPI JSON). Полный текст — docs/testing/test-cases.md.",
    )
    table(
        doc,
        ["ID", "Сценарий", "Ожидание"],
        [
            ("TC-001", "GET /status", "200 status=ok"),
            ("TC-002", "GET /status по HTTPS с CA", "https 200 без -k"),
            (
                "TC-003a/b",
                "GET /docs; GET /openapi.json",
                "200 swagger-ui; 200 openapi+/status",
            ),
            ("TC-004", "GET /services/{id} с токеном", "200 поля совпадают"),
            ("TC-005", "POST TD-01 → GET", "201 → 200"),
            ("TC-006", "GET отсутствующего id", "404"),
            ("TC-007", "POST TD-02..TD-06", "422…; TD-05=201"),
            ("TC-008", "GET /auth/me без токена", "401+detail"),
            (
                "TC-009/010",
                "Фильтр running; DELETE→GET",
                "200 только running; затем 404",
            ),
        ],
        widths=[3.0, 6.5, 6.5],
        size=9.5,
    )
    heading(doc, "4. Входные данные TD-01..TD-06", 1)
    para(
        doc,
        "Методы: классы эквивалентности (короткие/допустимые/длинные, валидный/невалидный статус, отсутствует поле) и граничные значения (name: 1 | 2…100 | 101; отдельно тип как альтернативная граница). TD-01 — эталон (201), TD-02/TD-03/TD-04/TD-06 — 422 без создания записей, TD-05 (name ровно 2) — положительный граничный вариант TC-005. Данные связаны с TC в docs/testing/test-data.md; реальные персональные данные, пароли и токены не используются.",
    )
    heading(doc, "5. Пробные проверки и матрица покрытия", 1)
    code(
        doc,
        """$ curl --cacert ca.crt https://cloudapp.test/status
200 {"status":"ok","service":"CloudApplication",...}   # TC-001 PASS (пробно)
$ curl https://cloudapp.test/services/999999   # без токена
401   # предусловие TC-006: с токеном в ЛР47 тот же запрос = 404 PASS""",
    )
    para(
        doc,
        "В ЛР 46 выполнены только TC-001 и предусловие TC-006; остальные случаи помечены NOT RUN и выполняются в ЛР 47 (все PASS, см. отчёт ЛР 47). Матрица покрытия: REQ-01…REQ-08 покрыты TC-001…TC-008 (8/8 = 100% выбранных требований); с СРСП REQ-09/TC-009/TC-010 — 9/9. Покрытие требований не означает проверки всех ситуаций и отсутствия дефектов.",
    )
    heading(doc, "6. Ответы на контрольные вопросы", 1)
    qa = [
        (
            "План тестирования?",
            "Документ с целями, объектами, границами, условиями и критериями приёмки до написания кейсов.",
        ),
        (
            "Объект против требования?",
            "Объект — что тестируем (API/компон component); требование — проверяемое свойство с однозначным ожиданием.",
        ),
        (
            "Положительный против отрицательного теста?",
            "Допустимые данные должны сработать; недопустимые — корректно отказать предусмотренным кодом.",
        ),
        (
            "404 как PASS?",
            "Если контракт требует 404 для отсутствующего объекта, получение 404 — успешный тест.",
        ),
        (
            "Статусы PASS/FAIL/BLOCKED/NOT RUN?",
            "PASS совпал; FAIL несоответствие; BLOCKED препятствие среды; NOT RUN ещё не выполнялся.",
        ),
        (
            "Зачем границы 2/3 и 50/51?",
            "Ошибки часто на ±1 от допустимого диапазона; классы эквивалентности сокращают перебор.",
        ),
        (
            "Коэффициент покрытия?",
            "Покрытые тестами требования / все выбранные требования (здесь 8/8, с СРСП 9/9).",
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
        "Разработан комплект тестовой документации (план, REQ-01…REQ-09, TC-001…TC-010, TD-01…TD-06, предварительные результаты) по фактическому OpenAPI стенда. Две пробные проверки подтвердили применимость сценариев; остальные выполнены в ЛР 47 и автоматизированы в ЛР 48. Документы сохранены в docs/testing/ без секретов.",
    )
    heading(doc, "Приложение А. Воспроизведение", 1)
    code(doc, "cd labs/lab-46\nbash scripts/lr46/run_lab46.sh")
    para(
        doc,
        "Журнал — docs/lr46_evidence.txt. Полное выполнение: см. ЛР 47 (run_lab47.py) и ЛР 48 (pytest).",
    )
    heading(doc, "Приложение Б. Файлы отчёта", 1)
    table(
        doc,
        ["Файл", "Содержание"],
        [
            ("labs/lab-46/docs/testing/test-plan.md", "план и требования"),
            ("labs/lab-46/docs/testing/test-cases.md", "TC-001..TC-010"),
            ("labs/lab-46/docs/testing/test-data.md", "TD-01..TD-06"),
            ("labs/lab-46/docs/testing/test-results.md", "предварительные результаты"),
            ("labs/lab-46/scripts/lr46/run_lab46.sh", "пробные проверки"),
            ("labs/lab-46/docs/lr46_evidence.txt", "полный журнал выполнения"),
            ("labs/lab-46/docs/lr46_report.docx", "настоящий отчёт"),
        ],
        widths=[8.5, 7.5],
    )
    doc.core_properties.title = "Отчёт по лабораторной работе № 46"
    doc.core_properties.subject = "Разработка плана и сценариев тестирования"
    doc.core_properties.author = "Cloud Application project"
    doc.save(out)


if __name__ == "__main__":
    plan = DOCS / "lr46_plan.png"
    build_plan_diagram(plan)
    out = DOCS / "lr46_report.docx"
    build_docx(plan, out)
    print(f"OK: {out} ({out.stat().st_size} bytes)")
