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
        "Рисунок 1. Контроль целостности резервной копии (ЛР 45)",
        [
            (
                (40, 170, 330, 330),
                "Эталон\nCSV + структура\n+ SHA256SUMS",
                "#DCE9F7",
                "#2F5597",
            ),
            (
                (430, 160, 760, 340),
                "Архив Custom\npg_restore --list\nTOC объектов",
                "#E2F0D9",
                "#548235",
            ),
            (
                (860, 160, 1190, 340),
                "Повреждения\nхвост / заголовок\nSHA FAILED",
                "#FFF2CC",
                "#BF9000",
            ),
            (
                (1290, 170, 1600, 330),
                "Контрольное\nвосстановление\nсверка PASS",
                "#FCE4EC",
                "#C00000",
            ),
        ],
        [
            ((330, 250), (430, 250), "etalon"),
            ((760, 250), (860, 250), "damage"),
            ((1190, 250), (1290, 250), "verify"),
        ],
        "Проверка по уровням: размер -> SHA-256 -> --list -> восстановление -> структура/данные -> ограничения.",
    )


def build_docx(arch_png: Path, out: Path):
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
    r = p.add_run("по лабораторной работе № 44 (продолжение)".replace("44", "45"))
    r.font.size = Pt(18)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(30)
    r = p.add_run("Проверка целостности резервных копий и контроль восстановления")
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
        "Объект: система резервного копирования PostgreSQL (после ЛР 44)",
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
        "2. Уровни проверки и эталон",
        "3. Повреждения копий",
        "4. Контрольное восстановление",
        "5. Проверка ограничений",
        "6. Автоматизация verify-backup.sh",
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
        "Сформировать навыки контроля целостности резервных копий: исследовать существующую систему копирования ЛР 44, изучить последовательные уровни проверки, формировать и проверять SHA-256, исследовать состав Custom-архива (pg_restore --list), смоделировать повреждение файла, выполнить контрольное восстановление в отдельную базу, проверить структуру, содержимое и ограничения, автоматизировать проверку и оформить протокол контрольного восстановления. Файл мог быть повреждён, оборван при передаче или подменён — одного успешного pg_dump недостаточно.",
    )
    heading(doc, "2. Уровни проверки и эталон", 1)
    doc.add_picture(str(arch_png), width=Cm(16.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 1 — Контроль целостности резервной копии")
    para(
        doc,
        "Проверка идёт от простого к сложному: размер → SHA-256 → --list → контрольное восстановление → сверка структуры (information_schema.columns) → сверка данных (CSV, порядок по id, время в UTC) → ограничения. Перед копией зафиксирован эталон именно учебной таблицы lr44_lab.backup_test (expected_records.csv, expected_count.txt, expected_structure.csv); схема во время эталона не менялась. SHA-256 (64 hex) записан в SHA256SUMS и перепроверен «-c» с кодом 0; контрольная сумма, посчитанная уже после повреждения, эталоном не является.",
    )
    heading(doc, "3. Повреждения копий", 1)
    table(
        doc,
        ["Эксперимент", "SHA-256", "pg_restore --list", "Допуск"],
        [
            ("Оригинал (эталон)", "OK (exit 0)", "читается, TOC с lr44_lab", "допущен"),
            (
                "Хвост: +'LR45 modified archive'",
                "FAILED",
                "может читаться (TOC цел)",
                "НЕ ДОПУСКАЕТСЯ",
            ),
            (
                "Заголовок: BROKEN в начало (dd/python)",
                "FAILED",
                "ошибка формата",
                "НЕ ДОПУСКАЕТСЯ",
            ),
        ],
        widths=[5.0, 3.4, 4.6, 3.5],
    )
    para(
        doc,
        "Размер повреждённого заголовком файла может не измениться, а успешный --list у изменённого хвоста — не доказательство неизменности. Поэтому решение принимается по SHA-256 раньше и независимо от --list; оригинал после экспериментов повторно проходит «-c» OK.",
    )
    heading(doc, "4. Контрольное восстановление", 1)
    para(
        doc,
        "Создана отдельная база cloudapp_lr45_* из template0; pg_restore выполнен с --no-owner --no-privileges --exit-on-error --single-transaction --verbose, журнал в restore.log, длительность ~1 с на учебной БД. Сверки: структура (diff пуст → Structure verification: PASS), количество (Record count: PASS), содержимое CSV (Data verification: PASS). Совпадение только числа записей недостаточно — сравнивается полное содержимое; information_schema подтверждает проверяемые свойства столбцов, но не все объекты БД, поэтому нужны данные и ограничения.",
    )
    heading(doc, "5. Проверка ограничений", 1)
    para(
        doc,
        "В контрольной БД тремя транзакциями (BEGIN…ROLLBACK, scripts/verify-constraints.sql) подтверждено: INSERT с description=NULL отклоняется (NOT NULL verification: PASS), дубль id с OVERRIDING SYSTEM VALUE отклоняется (Primary key verification: PASS), новая запись получает id больше максимума (Identity verification: PASS). После ROLLBACK число записей прежнее; последовательность при откате не возвращается — ещё один аргумент выполнять проверки только в тестовой базе.",
    )
    heading(doc, "6. Автоматизация verify-backup.sh", 1)
    para(
        doc,
        "Сценарий scripts/verify-backup.sh принимает каталог эталона, проверяет обязательные файлы, SHA-256, --list, создаёт уникальную cloudapp_lr45_* базу, восстанавливает, сверяет count/data/structure и ограничения, сохраняет протокол run_*/report.txt. Фактический запуск: Required files PASS → SHA-256 PASS → Archive inspection PASS → Control restore PASS → Record count/Data/Structure PASS → NOT NULL/PK/Identity PASS → Overall result: PASS. Дополнение backup.sh из задания (формирование .sha256 рядом с копией) в среде обеспечивается существующим backup.sh ЛР 41/44 с SHA-256; отсутствие .sha256 трактуется как неполнота процедуры.",
    )
    code(
        doc,
        """$ bash scripts/verify-backup.sh backups/lr45_<RUN_ID>
Cloud Application backup verification
Required files: PASS / SHA-256 verification: PASS / Archive inspection: PASS
Control restore: PASS / Record count: PASS / Data verification: PASS
Structure verification: PASS / NOT NULL: PASS / Primary key: PASS / Identity: PASS
Overall result: PASS""",
    )
    heading(doc, "7. Ответы на контрольные вопросы", 1)
    qa = [
        (
            "Создание копии против подтверждения пригодности?",
            "Копия может существовать и даже читаться, но не восстанавливаться; пригодность доказывает только контрольное восстановление.",
        ),
        (
            "Зачем SHA-256 до повреждения?",
            "Эталонная сумма делается при создании; сумма после порчи лишь фиксирует новое состояние.",
        ),
        (
            "--list вместо восстановления?",
            "--list показывает TOC, но повреждённые блоки данных могут вскрыться только при restore.",
        ),
        (
            "Зачем сверять структуру и данные отдельно?",
            "Структура без данных и count без содержимого пропускают несоответствия.",
        ),
        (
            "Почему проверки в тестовой БД?",
            "--clean/DELETE и откаты последовательностей опасны для основной базы; тестовая изолирует эксперимент.",
        ),
        (
            "Что даёт протокол run_*/report.txt?",
            "Воспроизводимый след проверки: что, когда и с каким итогом проверено.",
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
        "Эталонный комплект (архив + CSV-данные/структура + SHA-256) успешно пройден всеми уровнями: изменённая и повреждённая копии экспериментально отклонены по SHA-256, контрольное восстановление совпало по структуре, количеству и содержимому, ограничения NOT NULL/PK/identity работают. Автоматизация verify-backup.sh даёт PASS с протоколом; основное приложение (/status, HTTPS) не пострадало. Полноценное переключение приложения на восстановленную базу — предмет следующего блока тестирования.",
    )
    heading(doc, "Приложение А. Воспроизведение", 1)
    code(doc, "cd labs/lab-45\nbash scripts/lr45/run_lab45.sh")
    para(
        doc,
        "Журнал — docs/lr45_evidence.txt; эталон и протоколы — backups/lr45_<RUN_ID>/ (локально, не в Git).",
    )
    heading(doc, "Приложение Б. Файлы отчёта", 1)
    table(
        doc,
        ["Файл", "Содержание"],
        [
            (
                "labs/lab-45/scripts/verify-backup.sh",
                "автоматизированная проверка и протокол",
            ),
            (
                "labs/lab-45/scripts/verify-constraints.sql",
                "NOT NULL / PK / identity проверки",
            ),
            ("labs/lab-45/scripts/lr45/run_lab45.sh", "автоматизированный сценарий ЛР"),
            (
                "labs/lab-45/backups/lr45_*/ (локально)",
                "эталон, SHA256SUMS, run_*/report.txt",
            ),
            ("labs/lab-45/docs/lr45_evidence.txt", "полный журнал выполнения"),
            ("labs/lab-45/docs/lr45_report.docx", "настоящий отчёт"),
        ],
        widths=[8.5, 7.5],
    )
    doc.core_properties.title = "Отчёт по лабораторной работе № 45"
    doc.core_properties.subject = (
        "Проверка целостности резервных копий и контроль восстановления"
    )
    doc.core_properties.author = "Cloud Application project"
    doc.save(out)


if __name__ == "__main__":
    arch = DOCS / "lr45_arch.png"
    build_arch_diagram(arch)
    out = DOCS / "lr45_report.docx"
    build_docx(arch, out)
    print(f"OK: {out} ({out.stat().st_size} bytes)")
