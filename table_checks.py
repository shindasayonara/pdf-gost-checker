import re
import pymupdf as fitz

from config import (
    FONT_NAME,
    FONT_PATH_STR,
    ALLOWED_TABLE_FONTS,
    TABLE_TITLE_FONT_SIZE,
    FONT_SIZE_TOLERANCE,
    LEFT_MARGIN_PT,
    ALIGNMENT_TOLERANCE,
)

from element_classifier import (
    is_table_title,
    is_table_continuation,
)


def find_table_title_lines(all_lines, table_bbox):
    """
    Находит строки названия или продолжения таблицы непосредственно
    над верхней границей таблицы (в пределах 60 pt выше).
    """
    tab_top = table_bbox[1]
    candidate_lines = []

    for line in all_lines:
        line_bottom = line["bbox"][3]
        # Строка находится над таблицей на разумном расстоянии
        if tab_top - 65.0 <= line_bottom <= tab_top + 5.0:
            candidate_lines.append(line)

    candidate_lines.sort(key=lambda l: l["bbox"][1])

    # Проверяем, есть ли среди них явное начало таблицы
    title_lines = []
    found_title_start = False

    for line in candidate_lines:
        text = line["text"].strip()
        if is_table_title(text) or is_table_continuation(text):
            found_title_start = True
            title_lines.append(line)
        elif found_title_start:
            # Многострочное название таблицы
            if not text.endswith((".", "!", "?")):
                title_lines.append(line)
            else:
                title_lines.append(line)
                break

    return title_lines


def check_table_title(title_lines, is_continuation_expected=False):
    """
    Проверяет оформление заголовка таблицы по СТО 006–2025 (п. 8.7.5, 8.7.8).
    """
    issues = []
    if not title_lines:
        return issues

    full_text = " ".join(l["text"] for l in title_lines).strip()
    first_line = title_lines[0]

    # 1. Проверка на нежелательный знак №
    if re.search(r"Таблица\s*№", full_text, re.IGNORECASE):
        issues.append(
            "В названии таблицы не ставится знак «№» (СТО 006–2025, п. 8.7.5: 'Таблица 1 – ...')"
        )

    # 2. Проверка точки в конце названия
    if full_text.endswith("."):
        issues.append(
            "В конце наименования таблицы точка не ставится (СТО 006–2025, п. 8.7.5)"
        )

    # 3. Проверка точки после номера таблицы: 'Таблица 1. –' -> ошибка
    if re.search(r"^Таблица\s+\d+(?:\.\d+)?\.\s*–", full_text):
        issues.append(
            "После номера таблицы точка не ставится (СТО 006–2025, п. 8.7.5)"
        )

    # 4. Проверка дефиса вместо тире: 'Таблица 1 - ' -> ошибка (должно быть длинное/короткое тире '–')
    if re.search(r"^Таблица\s+\d+(?:\.\d+)?\s+-\s+[А-ЯЁA-Z]", full_text):
        issues.append(
            "Номер таблицы и наименование должны разделяться тире «–», а не дефисом (СТО 006–2025, п. 8.7.5)"
        )

    # 5. Проверка выравнивания (по левому краю, без абзацного отступа)
    left_x = first_line["bbox"][0]
    if abs(left_x - LEFT_MARGIN_PT) > ALIGNMENT_TOLERANCE * 1.5:
        issues.append(
            f"Название таблицы должно быть выровнено по левому краю без отступа: "
            f"левая граница {left_x:.1f}pt (ожидалось ~{LEFT_MARGIN_PT:.1f}pt, СТО 006–2025, п. 8.7.5)"
        )

    # 6. Проверка шрифта
    for l in title_lines:
        for span in l["spans"]:
            if span.get("is_math_symbol"):
                continue
            if span["font"] not in ALLOWED_TABLE_FONTS:
                issues.append(
                    f"Название таблицы: Недопустимый шрифт {span['font']} (ожидался Times New Roman)"
                )
                break

    return issues


def check_tables(
    report_page,
    page_num,
    problems,
    problem_counter,
    all_lines,
    page_obj=None,
):
    """
    Распознает таблицы с помощью PyMuPDF table finder и проверяет
    их подписи, структуру и оформление по СТО 006–2025.
    Возвращает (problem_counter, table_lines).
    """
    target_page = page_obj if page_obj is not None else report_page
    detected_tables = target_page.find_tables().tables

    table_lines = []
    processed_bboxes = []

     
    # 1. Проверка таблиц, найденных через PyMuPDF find_tables()
     
    for tab in detected_tables:
        tab_rect = fitz.Rect(tab.bbox)
        processed_bboxes.append(tab_rect)

        # Выделяем все строки, попадающие внутрь таблицы
        for line in all_lines:
            line_rect = fitz.Rect(line["bbox"])
            if tab_rect.intersects(line_rect):
                table_lines.append(line)

        # Проверка минимального количества граф и строк (СТО 8.7.4)
        tab_issues = []
        if tab.row_count < 2 or tab.col_count < 2:
            tab_issues.append(
                f"Таблица должна содержать не менее 2 граф и 2 строк (найдено {tab.col_count} граф, {tab.row_count} строк, СТО 006–2025, п. 8.7.4)"
            )

        # Поиск подписи над таблицей
        title_lines = find_table_title_lines(all_lines, tab.bbox)
        if title_lines:
            table_lines.extend(title_lines)
            title_issues = check_table_title(title_lines)
            tab_issues.extend(title_issues)
            title_bbox = [
                min(l["bbox"][0] for l in title_lines),
                min(l["bbox"][1] for l in title_lines),
                max(l["bbox"][2] for l in title_lines),
                max(l["bbox"][3] for l in title_lines),
            ]
            highlight_rect = fitz.Rect(title_bbox)
            display_text = " ".join(l["text"] for l in title_lines)
        else:
            highlight_rect = tab_rect
            display_text = f"Таблица ({tab.row_count}x{tab.col_count})"

        if tab_issues:
            report_page.draw_rect(
                highlight_rect,
                color=(1, 0, 0),
                width=1.5,
            )
            report_page.insert_text(
                (highlight_rect.x1 + 5, highlight_rect.y0 + 10),
                str(problem_counter),
                fontsize=10,
                color=(1, 0, 0),
                fontname=FONT_NAME,
                fontfile=FONT_PATH_STR,
            )
            problems.append({
                "page": page_num + 1,
                "text": display_text[:60] + ("..." if len(display_text) > 60 else ""),
                "issues": tab_issues,
            })
            problem_counter += 1

     
    # 2. Поиск отдельно стоящих подписей таблиц (если таблица не распознана сеткой)
     
    for line in all_lines:
        text = line["text"].strip()
        if (is_table_title(text) or is_table_continuation(text)) and line not in table_lines:
            table_lines.append(line)
            title_issues = check_table_title([line])
            if title_issues:
                rect = fitz.Rect(line["bbox"])
                report_page.draw_rect(rect, color=(1, 0, 0), width=1.5)
                report_page.insert_text(
                    (rect.x1 + 5, rect.y0 + 10),
                    str(problem_counter),
                    fontsize=10,
                    color=(1, 0, 0),
                    fontname=FONT_NAME,
                    fontfile=FONT_PATH_STR,
                )
                problems.append({
                    "page": page_num + 1,
                    "text": text[:60] + ("..." if len(text) > 60 else ""),
                    "issues": title_issues,
                })
                problem_counter += 1

    return problem_counter, table_lines
