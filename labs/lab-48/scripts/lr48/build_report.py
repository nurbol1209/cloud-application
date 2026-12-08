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


def build_auto_diagram(path: Path):
    img = Image.new("RGB", (1500, 640), "white")
    d = ImageDraw.Draw(img)
    d.text(
        (40, 24),
        "Рисунок 1. Автоматизированная проверка по HTTPS (ЛР 48)",
        font=font(25, True),
        fill=(10, 10, 10),
    )
    steps = [
        ("pytest fixture", "HTTPS-клиент с CA, timeout, без прокси-переменных"),
        ("httpx GET", "/status, /docs, /openapi.json, /auth/me"),
        ("Assert AAA", "код + тело (status/detail/swagger/openapi)"),
        ("Повтор + мутация", "5 passed x2; 200->201 FAILED; снова 5 passed"),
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
        "Только GET: записи не создаются и не удаляются; TLS проверяется, verify=False не используется.",
        font=font(19),
        fill=(90, 90, 90),
    )
    img.save(path, "PNG")


def build_docx(auto_png: Path, out: Path):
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
    r = p.add_run("по лабораторной работе № 48")
    r.font.size = Pt(18)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(30)
    r = p.add_run("Автоматизация тестирования")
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
        "Объект: HTTP API Cloud Application (pytest + httpx по HTTPS)",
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
        "2. Выбор тестов и окружение",
        "3. Разработка тестов (fixture + httpx)",
        "4. Выполнение и контролируемый отказ",
        "5. Ответы на контрольные вопросы",
        "6. Вывод",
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
        "Сформировать навыки разработки и повторного выполнения автоматизированных функциональных тестов HTTP API с использованием pytest: выбрать тестовые случаи из ЛР 46–47, подготовить окружение с проверкой TLS по учебному CA, создать набор положительных и отрицательных проверок (Arrange–Act–Assert), выполнить тесты повторно и проверить реакцию на ошибочное ожидание (контролируемый отказ), оформить результаты и сохранить тесты в Git для регрессионного использования.",
    )
    heading(doc, "2. Выбор тестов и окружение", 1)
    doc.add_picture(str(auto_png), width=Cm(16.0))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 1 — Автоматизированная проверка по HTTPS")
    para(
        doc,
        "В автоматизацию переведены только читающие сценарии: TC-001 (/status), TC-002 (HTTPS-схема), TC-003 двумя функциями (/docs Swagger UI и /openapi.json) и TC-008 (/auth/me без токена → 401+detail). CRUD/валидация/граничные данные не автоматизируются в обязательной части — нужны подготовка записей и изолированная среда. Окружение: корневое .venv проекта (pytest 9.2 + httpx) вместо отдельного .venv-test; база и CA — CLOUDAPP_URL/CLOUDAPP_CA, подключение на 127.0.0.1 с сохранением SNI/проверки имени cloudapp.test (аналог curl --resolve) — без правки системного hosts и без verify=False.",
    )
    heading(doc, "3. Разработка тестов (fixture + httpx)", 1)
    para(
        doc,
        "Файл tests/test_lr48_api.py: fixture создаёт httpx-клиент с ssl-контекстом учебного CA (timeout=10, trust_env=False, follow_redirects=False) и закрывает его после теста; пять функций test_* выполняют GET и проверяют не только код, но и тело (status=ok, swagger-ui, openapi+paths[/status], detail у 401). Тесты не создают и не удаляют записи. Внешний HTTPS через httpx охватывает сеть и Nginx, в отличие от внутрипроцессного FastAPI TestClient.",
    )
    code(
        doc,
        """@pytest.fixture
def client():
    context = ssl.create_default_context(cafile=os.environ["CLOUDAPP_CA"])
    transport = ResolveTransport(httpx.HTTPTransport(verify=context, retries=1))
    with httpx.Client(base_url="https://cloudapp.test", transport=transport,
                      timeout=10, trust_env=False, follow_redirects=False) as c:
        yield c""",
    )
    heading(doc, "4. Выполнение и контролируемый отказ", 1)
    table(
        doc,
        ["Запуск", "Команда", "Итог"],
        [
            ("1 (-v)", "pytest tests/test_lr48_api.py -v", "5 passed (0.19s)"),
            ("2 (-q)", "pytest tests/test_lr48_api.py -q", "5 passed (0.18s)"),
            (
                "Контроль (мутация)",
                "…::test_tc001_status с ожиданием 201",
                "1 failed: AssertionError assert 200 == 201",
            ),
            ("Итоговый (-q)", "восстановлено ожидание 200", "5 passed (0.19s)"),
        ],
        widths=[3.4, 7.0, 5.6],
    )
    para(
        doc,
        "TC-003 считается пройденным только при прохождении обеих функций — выполнено. ERROR/SKIPPED в итоговых запусках нет; ConnectError/ошибки окружения отличались бы от FAIL (несовпадение ожидания) и фиксировались бы как BLOCKED. Контролируемый FAILED — демонстрация чувствительности теста, а не дефект приложения: после возврата ожидания набор снова зелёный, мутация в файле не оставлена. Выводы — docs/lr48_run1.txt, lr48_run2.txt, lr48_controlled_fail.txt, lr48_final_run.txt; сводка — docs/testing/automation-results.md.",
    )
    heading(doc, "5. Ответы на контрольные вопросы", 1)
    qa = [
        (
            "Автоматический тест против ручного?",
            "Код повторно выполняет и сравнивает с эталоном без ручных действий; ручной подвержен пропуску шагов.",
        ),
        (
            "Зачем fixture?",
            "Один раз создать/закрыть клиент с TLS-конфигурацией и переиспользовать во всех тестах.",
        ),
        (
            "Код и тело ответа?",
            "200 с чужим телом — тоже несоответствие; проверяем status/detail/swagger/openapi.",
        ),
        (
            "401 может быть PASSED?",
            "Да, если контракт требует 401 без токена: тест проверяет именно этот отказ.",
        ),
        (
            "httpx против TestClient?",
            "httpx идёт через сеть/Nginx/TLS; TestClient — внутри процесса без сети и прокси.",
        ),
        (
            "Окружение против дефекта?",
            "ConnectError/CA/DNS — BLOCKED окружения; AssertionError при живом стенде — FAIL несоответствия.",
        ),
        (
            "Зачем контролируемый отказ и повтор?",
            "Доказывают, что тест реально проверяет (не всегда PASSED) и стабилен при повторе.",
        ),
        (
            "Изоляция данных и секретов?",
            "Тесты только GET; CA/токены/окружение вне Git, иначе утечка и ложные результаты.",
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
    heading(doc, "6. Вывод", 1)
    para(
        doc,
        "Создан воспроизводимый набор из пяти автоматизированных проверок по HTTPS: два обычных запуска и итоговый после контролируемого отказа — 5 passed, мутация 200→201 корректно дала FAILED и была откачена. Тесты сохраняются в Git вместе с automation-results.md для регрессионного контроля; секреты, виртуальное окружение и кэши в репозиторий не попадают.",
    )
    heading(doc, "Приложение А. Воспроизведение", 1)
    code(
        doc,
        "CLOUDAPP_URL=https://cloudapp.test CLOUDAPP_CA=labs/lab-42/deploy/nginx/tls/ca.crt\n.venv/Scripts/python.exe -m pytest labs/lab-48/tests/test_lr48_api.py -v",
    )
    para(
        doc,
        "Выводы прогонов — в docs/lr48_*.txt. При расхождении контракта /status или /auth/me сначала уточнить его по ЛР 47, не подгонять ожидания под факт задним числом.",
    )
    heading(doc, "Приложение Б. Файлы отчёта", 1)
    table(
        doc,
        ["Файл", "Содержание"],
        [
            ("labs/lab-48/tests/test_lr48_api.py", "5 автоматизированных тестов"),
            (
                "labs/lab-48/docs/testing/automation-results.md",
                "итоги запусков и контроля",
            ),
            (
                "labs/lab-48/docs/lr48_run1.txt / run2 / controlled_fail / final_run",
                "выводы pytest",
            ),
            ("labs/lab-48/.gitignore", ".venv-test/, .pytest_cache/ исключены"),
            ("labs/lab-48/docs/lr48_report.docx", "настоящий отчёт"),
        ],
        widths=[8.5, 7.5],
    )
    doc.core_properties.title = "Отчёт по лабораторной работе № 48"
    doc.core_properties.subject = "Автоматизация тестирования"
    doc.core_properties.author = "Cloud Application project"
    doc.save(out)


if __name__ == "__main__":
    auto = DOCS / "lr48_auto.png"
    build_auto_diagram(auto)
    out = DOCS / "lr48_report.docx"
    build_docx(auto, out)
    print(f"OK: {out} ({out.stat().st_size} bytes)")
