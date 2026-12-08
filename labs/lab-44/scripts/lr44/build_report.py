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
        "Рисунок 1. Хранение данных и резервное копирование (ЛР 44)",
        [
            (
                (40, 170, 330, 330),
                "Docker Volume\npostgres_data\nпостоянное хранение",
                "#DCE9F7",
                "#2F5597",
            ),
            (
                (430, 160, 760, 340),
                "pg_dump\nPlain .sql / Custom .dump\nво временный файл",
                "#E2F0D9",
                "#548235",
            ),
            (
                (860, 160, 1190, 340),
                "backups/\nchmod 700, umask 077\nвне контейнера",
                "#FFF2CC",
                "#BF9000",
            ),
            (
                (1290, 170, 1600, 330),
                "Тестовые БД\npsql / pg_restore\nвосстановление",
                "#FCE4EC",
                "#C00000",
            ),
        ],
        [
            ((330, 250), (430, 250), "dump"),
            ((760, 250), (860, 250), "store"),
            ((1190, 250), (1290, 250), "restore"),
        ],
        "Том переживает пересоздание контейнера, но не ошибочное удаление: нужна отдельная копия. Восстановление - только в тестовые БД.",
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
    r = p.add_run("по лабораторной работе № 44")
    r.font.size = Pt(18)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(30)
    r = p.add_run("Резервное копирование и восстановление базы данных")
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
        "Объект: PostgreSQL системы Cloud Application (после ЛР 43)",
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
        "2. Хранение данных и подготовка",
        "3. Копии в форматах Plain и Custom",
        "4. Восстановление в тестовые базы",
        "5. Потеря данных и повторное восстановление",
        "6. Автоматизация и RPO",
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
        "Сформировать навыки резервного копирования и восстановления базы данных многокомпонентного Cloud Application: исследовать архитектуру хранения (Docker Volume против логической копии), определить параметры PostgreSQL и постоянного хранилища, подготовить контрольные данные, создать копии в различных форматах (Plain и Custom), восстановить их в отдельные тестовые базы, смоделировать потерю данных и повторное восстановление, исследовать влияние момента копии на полноту (RPO), автоматизировать копирование и подтвердить сохранность приложения и сетевой защиты.",
    )
    heading(doc, "2. Хранение данных и подготовка", 1)
    doc.add_picture(str(arch_png), width=Cm(16.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 1 — Хранение данных и резервное копирование")
    para(
        doc,
        "Данные лежат в именованном Docker Volume postgres_data (inspect Mounts в журнале); том переживает stop/recreate контейнера, но ошибочное удаление записей его не спасает. Используется полное логическое копирование отдельной БД (pg_dump без остановки приложения; копия БД не включает глобальные объекты кластера, например роли). Контрольные данные вынесены в отдельную схему lr44_lab.backup_test (identity-PK, NOT NULL description, 3 записи), чтобы не смешиваться с таблицами приложения. Параметры БД и пользователя прочитаны из окружения контейнера db; pg_isready — accepting connections.",
    )
    heading(doc, "3. Копии в форматах Plain и Custom", 1)
    para(
        doc,
        "Каталог backups создан вне контейнера с chmod 700, новые файлы — под umask 077. Одна серия BACKUP_ID дала две копии: Plain (.sql, pg_dump -Fp --no-owner --no-privileges, ~18K, читаемый SQL, восстановление psql) и Custom (.dump, pg_dump -Fc, ~26K, архив pg_restore с TOC). Обе писались сначала во временный .tmp и переименовывались только при успехе; бинарный dump идёт напрямую в файл без служебных заголовков обёрток (иначе архив портится, что уже наблюдалось в ЛР 41).",
    )
    table(
        doc,
        ["Формат", "Файл", "Восстановление", "Особенности"],
        [
            (
                "Plain (-Fp)",
                "…sql (~18K)",
                "psql --single-transaction",
                "Текст SQL; --no-owner/--no-privileges упрощают учебное восстановление, но не воспроизводят все права",
            ),
            (
                "Custom (-Fc)",
                "…dump (~26K)",
                "pg_restore --list/--clean",
                "Сжатый архив с TOC; выборочное восстановление; основной формат следующих работ",
            ),
        ],
        widths=[3.2, 3.4, 5.0, 5.4],
    )
    heading(doc, "4. Восстановление в тестовые базы", 1)
    para(
        doc,
        "Созданы пустые базы из template0: cloudapp_lr44_sql (из .sql через psql с ON_ERROR_STOP и одной транзакцией) и cloudapp_lr44_restore (из .dump через pg_restore --no-owner --no-privileges --exit-on-error --single-transaction). В обеих контрольная таблица содержит те же 3 записи; основная БД при этом не переключалась, приложение через HTTPS продолжало работать.",
    )
    heading(doc, "5. Потеря данных и повторное восстановление", 1)
    para(
        doc,
        "В тестовой базе cloudapp_lr44_restore выполнено DELETE FROM lr44_lab.backup_test (count 3 → 0), в основной БД счётчик остался 3 — потеря изолирована. Повторное восстановление выполнено pg_restore с --clean --if-exists (опасный параметр: разрешён только для тестовой базы с именем cloudapp_lr44_* и отличной от основной): записи 1–3 снова на месте. Автоматическая защита имени в сценарии запрещает DELETE/--clean при несовпадении соглашения об именовании.",
    )
    heading(doc, "6. Автоматизация и RPO", 1)
    para(
        doc,
        "Сценарий scripts/backup.sh (наследие ЛР 41, формализовано в ЛР 44): читает DB_USER/DB_NAME из контейнера, пишет во временный файл, проверяет непустоту и pg_restore --list, атомарно переименовывает и считает SHA-256; trap удаляет временный файл при сбое. Копии и .sql исключены из Git. Отдельный RPO-эксперимент ЛР 41 (v1: 1–3, v2: 1–5, запись без копии потеряна) показывает, что полнота восстановления определяется моментом копии: изменения после неё из архива не восстанавливаются.",
    )
    code(
        doc,
        """$ bash scripts/backup.sh
Starting database backup (project=cloudapp-lr40, db=cloud_application)...
Backup completed successfully
File: .../backups/cloudapp_20261209_031358.dump  (26K)
fdd95093... *cloudapp_20261209_031358.dump""",
    )
    heading(doc, "7. Ответы на контрольные вопросы", 1)
    qa = [
        (
            "Том против копии?",
            "Том — постоянное хранение рядом с данными; копия — отдельный архив для возврата после ошибочного удаления/повреждения.",
        ),
        (
            "Логическое против физического копирования?",
            "Логическое сохраняет структуру и данные командами/SQL-архивом; физическое — файлы БД средствами PostgreSQL.",
        ),
        (
            "Plain против Custom?",
            "Plain — текст SQL для psql; Custom — бинарный архив pg_restore с TOC, сжатием и выборочным восстановлением.",
        ),
        (
            "Зачем временный .tmp?",
            "Незавершённый файл не должен приниматься за готовую копию; переименование — только после успеха.",
        ),
        (
            "Опасность --clean?",
            "Удаляет объекты перед созданием: на основной БД это потеря данных, поэтому только тестовая база.",
        ),
        (
            "Что такое RPO на эксперименте?",
            "Запись после последней копии невосстановима: потеря равна интервалу с момента копии.",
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
        "Созданы и проверены две логические копии одной серии (Plain и Custom), обе восстановлены в изолированные тестовые базы, моделирование потери и повторное восстановление с --clean вернули контрольные записи без затрагивания основной БД. Автоматизация backup.sh и защита имён тестовых баз включены; приложение и сетевая защита ЛР 43 сохранены. Следующая работа (ЛР 45) исследует проверку целостности этих копий.",
    )
    heading(doc, "Приложение А. Воспроизведение", 1)
    code(doc, "cd labs/lab-44\nbash scripts/lr44/run_lab44.sh")
    para(
        doc,
        "Журнал — docs/lr44_evidence.txt. Копии лежат локально в backups/ и в Git не попадают.",
    )
    heading(doc, "Приложение Б. Файлы отчёта", 1)
    table(
        doc,
        ["Файл", "Содержание"],
        [
            (
                "labs/lab-44/scripts/backup.sh",
                "автоматизированное копирование Custom + SHA-256",
            ),
            ("labs/lab-44/scripts/lr44/run_lab44.sh", "автоматизированный сценарий ЛР"),
            ("labs/lab-44/.gitignore", "backups/, *.dump, *.sql исключены"),
            ("labs/lab-44/docs/lr44_evidence.txt", "полный журнал выполнения"),
            ("labs/lab-44/docs/lr44_report.docx", "настоящий отчёт"),
        ],
        widths=[8.5, 7.5],
    )
    doc.core_properties.title = "Отчёт по лабораторной работе № 44"
    doc.core_properties.subject = "Резервное копирование и восстановление базы данных"
    doc.core_properties.author = "Cloud Application project"
    doc.save(out)


if __name__ == "__main__":
    arch = DOCS / "lr44_arch.png"
    build_arch_diagram(arch)
    out = DOCS / "lr44_report.docx"
    build_docx(arch, out)
    print(f"OK: {out} ({out.stat().st_size} bytes)")
