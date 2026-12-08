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




def build_backup_diagram(path: Path):
    img = Image.new("RGB", (1700, 760), "white")
    d = ImageDraw.Draw(img)
    d.text((40, 24), "Рисунок 1. Резервное копирование и восстановление (ЛР 41)", font=font(26, True), fill=(10, 10, 10))
    box(d, (40, 170, 330, 330), "Основная БД\ncloud_application\nbackup_test: 1-6", "#DCE9F7", "#2F5597")
    box(d, (430, 160, 760, 340), "pg_dump -Fc\nbackups/*.dump\n+ SHA-256", "#E2F0D9", "#548235")
    box(d, (860, 160, 1190, 340), "Тестовая БД\ncloudapp_restore*\npg_restore", "#FFF2CC", "#BF9000")
    box(d, (1290, 160, 1600, 340), "Проверка\ncmp/diff\nSUCCESS", "#FCE4EC", "#C00000")
    arrow(d, (330, 250), (430, 250), "dump")
    arrow(d, (760, 250), (860, 250), "restore")
    arrow(d, (1190, 250), (1290, 250), "verify")
    d.rounded_rectangle((430, 470, 1600, 710), radius=18, outline="#7F7F7F", width=3, fill="#F7F7F7")
    d.text((455, 482), "Точки восстановления:  v1 = записи 1-3   |   v2 = записи 1-5   |   запись 6 — только в основной БД (потеря = RPO)", font=font(20, True), fill=(20, 40, 90))
    box(d, (470, 540, 800, 660), "v1\nкопия до №4,№5", "#EDE7F6", "#5B3F98", fnt=font(19))
    box(d, (870, 540, 1200, 660), "v2\nкопия до №6", "#EDE7F6", "#5B3F98", fnt=font(19))
    box(d, (1270, 540, 1560, 660), "Основная\nактуальна", "#E2F0D9", "#548235", fnt=font(19))
    d.text((40, 400), "Восстановление — только в тестовую БД", font=font(20, True), fill=(192, 0, 0))
    d.text((40, 445), "Основное приложение эксперимент не затрагивает", font=font(19), fill=(90, 90, 90))
    img.save(path, "PNG")


def build_flow_diagram(path: Path):
    img = Image.new("RGB", (1400, 820), "white")
    d = ImageDraw.Draw(img)
    d.text((40, 24), "Рисунок 2. Автоматизированное резервное копирование (scripts/backup.sh)", font=font(24, True), fill=(10, 10, 10))
    steps = [
        ("1. Параметры из контейнера", "POSTGRES_USER / POSTGRES_DB → имя файла по дате"),
        ("2. pg_dump -Fc во временный файл", "бинарь идёт напрямую, без служебных заголовков"),
        ("3. Проверка читаемости", "pg_restore --list + размер (test -s)"),
        ("4. Атомарная публикация", "mv tmp → cloudapp_<дата>.dump + SHA-256"),
    ]
    y = 110
    for title, detail in steps:
        d.rounded_rectangle((120, y, 1280, y + 115), radius=14, fill="#DCE9F7", outline="#2F5597", width=3)
        d.text((145, y + 16), title, font=font(24, True), fill=(20, 40, 90))
        d.text((145, y + 54), detail, font=font(19), fill=(40, 40, 40))
        if y + 115 < 110 + 4 * 140:
            arrow(d, (700, y + 115), (700, y + 148))
        y += 150
    d.text((120, y + 6), "Незавершённая копия никогда не считается готовой: временный файл удаляется ловушкой EXIT.", font=font(18), fill=(90, 90, 90))
    img.save(path, "PNG")


def build_docx(backup_png: Path, flow_png: Path, out: Path):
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
    run = p.add_run("по лабораторной работе № 41")
    run.font.size = Pt(18)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(30)
    run = p.add_run("Резервное копирование и восстановление базы данных")
    run.bold = True
    run.font.size = Pt(20)
    para(doc, "Профессиональный модуль: ПМ3. Разработка и эксплуатация облачных систем", align="center", first_line=0)
    para(doc, "Результат обучения: РО 3.2. Эксплуатировать облачные системы", align="center", first_line=0)
    para(doc, "Объект: база данных PostgreSQL системы Cloud Application (Docker Compose)", align="center", first_line=0)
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
        "1. Цель работы", "2. Теория: тома, pg_dump/pg_restore, RPO/RTO, 3-2-1",
        "3. Подготовка и контрольная таблица", "4. Создание резервной копии (v1)",
        "5. Проверка копии и моделирование потери данных", "6. Восстановление",
        "7. Автоматизация scripts/backup.sh", "8. Самостоятельный эксперимент v1/v2",
        "9. Ответы на контрольные вопросы", "10. Вывод",
        "Приложение А. Воспроизведение", "Приложение Б. Файлы отчёта",
    ]:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(2)
        run = p.add_run(item)
        run.font.size = Pt(12)
    doc.add_page_break()

    heading(doc, "1. Цель работы", 1)
    para(doc, "Сформировать практические навыки организации резервного копирования и восстановления данных облачного приложения: исследовать хранение данных в контейнеризированной системе (Docker Volume не заменяет копию), подготовить БД, выполнить полное логическое копирование средствами PostgreSQL в Custom Format (-Fc), проверить состав и целостность архива (pg_restore --list + SHA-256), смоделировать потерю данных в изолированной тестовой базе, восстановить данные и подтвердить полноту, автоматизировать копирование сценарием scripts/backup.sh и оценить влияние периодичности копий на объём потери (RPO/RTO).")

    heading(doc, "2. Теория: тома, pg_dump/pg_restore, RPO/RTO, 3-2-1", 1)
    para(doc, "Постоянный том Docker сохраняет данные независимо от жизненного цикла контейнера, но при ошибочном удалении записей, повреждении или удалении самого тома данные теряются — том не является резервной копией. Полное логическое копирование (pg_dump в архивный Custom Format) позволяет просматривать состав архива и выборочно восстанавливать объекты; инкрементальное и дифференциальное копирование экономят место и время ценой сложности цепочки восстановления. RPO — допустимый период потери данных (добавленные после копии изменения теряются), RTO — допустимое время восстановления работоспособности. Правило 3-2-1: три копии (основная + две резервные) на двух разных носителях, одна — вне основной площадки; в учебной работе копии лежат на той же VM, поэтому от полного отказа VM они не защищают. Наличие файла копии не гарантирует восстанавливаемость — нужна пробная проверка восстановлением.")
    doc.add_picture(str(backup_png), width=Cm(16.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 1 — Резервное копирование и восстановление данных")

    heading(doc, "3. Подготовка и контрольная таблица", 1)
    para(doc, "Проверены контейнеры стека ЛР 39/40, имя БД и пользователь внутри контейнера db, подключение psql: SELECT current_database(), now() и список таблиц. Создана учебная таблица backup_test (id SERIAL, description, created_at) с тремя контрольными записями; таблица не изменяет существующие таблицы приложения.")
    code(doc, """$ docker compose exec -T db sh -c 'printf "Database: %s User: %s" "$POSTGRES_DB" "$POSTGRES_USER"'
Database: cloud_application User: postgres
$ psql -c "CREATE TABLE IF NOT EXISTS backup_test (...); INSERT ... VALUES (...1),(...2),(...3); SELECT *"
 1 | Cloud Application: контрольная запись 1
 2 | Cloud Application: контрольная запись 2
 3 | Cloud Application: контрольная запись 3""")

    heading(doc, "4. Создание резервной копии (v1)", 1)
    para(doc, "Каталог backups создан вне контейнера (chmod 700). Копия формата Custom выполнена pg_dump -Fc в файл backups/cloudapp_<дата_время>.dump; параметр -T при exec отключает псевдотерминал, что критично для бинарных архивов. Критический нюанс среды: pg_dump нельзя запускать через обёртку run() с печатью заголовка в тот же stdout — заголовок попадёт в бинарник и испортит архив (это наблюдалось на первом прогоне: «input file does not appear to be a valid tar archive»). После исправления копия валидна: pg_restore --list читает TOC, SHA-256 записан в .dump.sha256.")
    code(doc, """$ docker compose exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" -Fc > "$BACKUP_FILE"
$ ls -lh "$BACKUP_FILE"          # ~24K, непустой
$ cat "$BACKUP_FILE.sha256"      # контрольная сумма сохранена
$ docker compose exec -T db pg_restore --list < "$BACKUP_FILE" | grep backup_test
TABLE public backup_test / TABLE DATA / SEQUENCE ...""")

    heading(doc, "5. Проверка копии и моделирование потери данных", 1)
    para(doc, "Создана тестовая база cloudapp_restore (имя отличается от основной), выполнено первоначальное восстановление --no-owner --exit-on-error, контрольные записи присутствуют. Затем в ТЕСТОВОЙ базе смоделирована авария DELETE FROM backup_test: счётчик стал 0, а в основной базе остался 3 — эксперимент изолирован и приложение не остановлено. Именно поэтому восстановление безопасно выполнять только в тестовую базу.")
    code(doc, """$ createdb cloudapp_restore
$ pg_restore -d cloudapp_restore --no-owner --exit-on-error < "$BACKUP_FILE"
$ psql -d cloudapp_restore -c "SELECT * FROM backup_test;"   # 1-3 видны
$ psql -d cloudapp_restore -c "DELETE FROM backup_test;"
$ psql -d cloudapp_restore -At -c "SELECT COUNT(*) FROM backup_test;"  # 0
$ psql -d cloud_application -At -c "SELECT COUNT(*) FROM backup_test;" # 3 без изменений""")

    heading(doc, "6. Восстановление", 1)
    para(doc, "Восстановление в тестовую базу (--clean --if-exists --no-owner --exit-on-error --single-transaction): --clean разрешён только для тестовой базы (удаляет восстанавливаемые объекты перед созданием), --single-transaction избегает частичного применения при ошибке. Полнота подтверждена сравнением выборок основной и восстановленной баз (source_records.txt / restored_records.txt, diff пуст, cmp → SUCCESS); внутренний /status приложения = 200.")
    code(doc, """$ pg_restore -d cloudapp_restore --clean --if-exists --no-owner \\
    --exit-on-error --single-transaction < "$BACKUP_FILE"
$ psql -d cloudapp_restore -c "SELECT * FROM backup_test ORDER BY id;"  # 1-3 снова на месте
$ diff -u backups/source_records.txt backups/restored_records.txt  # (пусто)
Verification: SUCCESS""")

    heading(doc, "7. Автоматизация scripts/backup.sh", 1)
    doc.add_picture(str(flow_png), width=Cm(14.5))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption(doc, "Рисунок 2 — Алгоритм автоматизированного резервного копирования")
    para(doc, "Сценарий scripts/backup.sh: umask 077, параметры подключения читает из контейнера db, проект стека параметризуется COMPOSE_PROJECT_NAME (по умолчанию cloudapp-lr40). Пишет во временный .tmp, проверяет непустоту и pg_restore --list, лишь затем атомарно переименовывает в cloudapp_<дата>.dump и считает SHA-256. trap удаляет временный файл при прерывании. Файл .gitignore дополнен backups/, *.dump, *.dump.sha256 — копии содержат данные и хеши паролей и в публичный Git не попадают (git status --short их не показывает). Ежедневный запуск можно подключить cron-строкой 0 2 * * * /path/scripts/backup.sh с абсолютным путём и доступом пользователя к Docker.")
    code(doc, """#!/usr/bin/env bash
set -Eeuo pipefail; umask 077
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; cd "$PROJECT_DIR"
COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-cloudapp-lr40}"; export COMPOSE_PROJECT_NAME
DB_USER=$(docker compose exec -T db printenv POSTGRES_USER)
DB_NAME=$(docker compose exec -T db printenv POSTGRES_DB)
BACKUP_FILE="$PROJECT_DIR/backups/cloudapp_$(date +%Y%m%d_%H%M%S).dump"
TEMP_FILE="${BACKUP_FILE}.tmp"; trap 'rm -f "$TEMP_FILE"' EXIT
docker compose exec -T db pg_dump -U "$DB_USER" -d "$DB_NAME" -Fc > "$TEMP_FILE"
test -s "$TEMP_FILE"
docker compose exec -T db pg_restore --list < "$TEMP_FILE" > /dev/null
mv "$TEMP_FILE" "$BACKUP_FILE"; trap - EXIT
sha256sum "$BACKUP_FILE" > "${BACKUP_FILE}.sha256\"""")

    heading(doc, "8. Самостоятельный эксперимент v1/v2", 1)
    para(doc, "В основную таблицу добавлены записи 4 и 5, создана вторая копия сценарием backup.sh (v2), затем добавлена запись 6 БЕЗ новой копии. Копии v1 и v2 восстановлены в отдельные базы cloudapp_restore_v1 / cloudapp_restore_v2. Замеры: backup ≈ 2 с, restore ≈ 0–1 с на учебной БД (~24K); при росте объёма БД оба показателя растут вместе с размером и числом объектов.")
    table(doc, ["База", "Содержимое backup_test", "Вывод"], [
        ("cloud_application (основная)", "записи 1-6", "актуально"),
        ("cloudapp_restore_v1 (из v1)", "записи 1-3", "нет №4, №5, №6"),
        ("cloudapp_restore_v2 (из v2)", "записи 1-5", "нет №6"),
        ("cloudapp_restore (основной эксперимент)", "записи 1-3 восстановлены", "Verification SUCCESS"),
    ], widths=[6.5, 5.0, 5.5])
    para(doc, "Запись 6 отсутствует во всех копиях и из них невосстановима: объём потери равен изменениям, внесённым после последней копии (RPO). Чем реже копии, тем больше потенциальная потеря; чем больше БД, тем длиннее и backup, и restore (RTO).")

    heading(doc, "9. Ответы на контрольные вопросы", 1)
    qa = [
        ("Роль резервного копирования?", "Гарантировать возврат данных и работоспособности после ошибок, сбоев и повреждений."),
        ("Почему Volume не заменяет копию?", "Том живёт рядом с данными: ошибочная операция или удаление тома уничтожает и «копию»."),
        ("Полное против инкрементального/дифференциального?", "Полное копирует всё; инкрементальное — изменения с прошлой копии; дифференциальное — с последнего полного."),
        ("pg_dump и pg_restore?", "pg_dump создаёт логический архив БД; pg_restore просматривает (--list) и восстанавливает его."),
        ("Преимущества Custom Format (-Fc)?", "Сжатие, список объектов, выборочное восстановление, параллельность."),
        ("Контрольная сумма?", "SHA-256 обнаруживает изменение или повреждение файла после создания."),
        ("Зачем пробное восстановление?", "Файл может читаться, но восстановление при этом падать; проба — единственное доказательство пригодности."),
        ("Зачем тестовая БД?", "Чтобы эксперимент с удалением/восстановлением не нарушал работу основного приложения."),
        ("RPO и RTO?", "RPO — допустимая потеря данных по времени; RTO — допустимое время восстановления сервиса."),
        ("Что теряется при старой копии?", "Все изменения после момента копии невосстановимы из этого архива."),
        ("Правило 3-2-1?", "3 копии данных, 2 носителя, 1 вне основной площадки."),
        ("Почему копии нельзя в публичный Git?", "В дампе — записи пользователей и хеши паролей; публикация равна утечке."),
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
    para(doc, "Реализован и проверен полный цикл: контрольная таблица → pg_dump -Fc (v1) → проверка --list и SHA-256 → моделирование потери в тестовой БД → восстановление --single-transaction → сравнение cmp = SUCCESS. Автоматизация scripts/backup.sh пишет проверенные копии атомарно; самостоятельный эксперимент показал зависимость полноты от момента копии (v1: 1-3, v2: 1-5, №6 потеряна). Копии защищены правами и исключены из Git; правило 3-2-1 зафиксировано как целевая эксплуатационная модель.")

    heading(doc, "Приложение А. Воспроизведение", 1)
    code(doc, """cd labs/lab-41
bash scripts/lr41/run_lab41.sh""")
    para(doc, "Сценарий ЛР 41: проверка контейнеров и БД, контрольная таблица, копия v1, тестовая БД и DELETE, восстановление и сравнение, scripts/backup.sh, эксперимент v1/v2/№6, замеры времени. Стек cloudapp-lr40 остаётся запущенным для ЛР 42; тестовые базы cloudapp_restore* сохранены для проверки. Остановка: docker compose -p cloudapp-lr40 down.")

    heading(doc, "Приложение Б. Файлы отчёта", 1)
    table(doc, ["Файл", "Содержание"], [
        ("labs/lab-41/scripts/backup.sh", "автоматизированное копирование (атомарно + SHA-256)"),
        ("labs/lab-41/scripts/lr41/run_lab41.sh", "автоматизированный сценарий ЛР"),
        ("labs/lab-41/.gitignore", "backups/, *.dump, *.dump.sha256 исключены"),
        ("labs/lab-41/backups/* (локально, не в Git)", "копии .dump и .sha256"),
        ("labs/lab-41/docs/lr41_evidence.txt", "полный журнал выполнения"),
        ("labs/lab-41/docs/lr41_report.docx", "настоящий отчёт"),
    ], widths=[8.5, 7.5])

    doc.core_properties.title = "Отчёт по лабораторной работе № 41"
    doc.core_properties.subject = "Резервное копирование и восстановление базы данных"
    doc.core_properties.author = "Cloud Application project"
    doc.save(out)


if __name__ == "__main__":
    backup = DOCS / "lr41_backup.png"
    flow = DOCS / "lr41_flow.png"
    build_backup_diagram(backup)
    build_flow_diagram(flow)
    out = DOCS / "lr41_report.docx"
    build_docx(backup, flow, out)
    print(f"OK: {out} ({out.stat().st_size} bytes)")
