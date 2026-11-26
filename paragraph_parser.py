import re
from statistics import median
import pymupdf as fitz

from config import (
    LEFT_MARGIN_PT,
    REQUIRED_INDENT,
    INDENT_TOLERANCE,
)

from element_classifier import (
    classify_line,
    TOC_LINE,
    FORMULA_LINE,
    EXPLANATION_LINE,
    TABLE_CONTINUATION,
    TABLE_TITLE,
    FIGURE_TITLE,
)


 
# Проверка принадлежности строки к исключённой области
 

def is_line_excluded(line, excluded_bboxes):
    """
    Проверяет, пересекается ли строка с одной из областей,
    исключённых из анализа обычных абзацев, или является специальным элементом.
    """
    line_rect = fitz.Rect(line["bbox"])

    # Геометрическое пересечение с исключенными областями (таблицы, рисунки, заголовки)
    if any(line_rect.intersects(fitz.Rect(bbox)) for bbox in excluded_bboxes):
        return True

    # Номера страниц
    if line.get("is_page_number"):
        return True

    # Строки оглавления, продолжения таблиц, подписи
    c_type = classify_line(line)
    if c_type in {TOC_LINE, TABLE_CONTINUATION, TABLE_TITLE, FIGURE_TITLE, FORMULA_LINE}:
        return True

    return False


 
# Разделение строк на группы
 

def split_into_groups(all_lines, excluded_bboxes):
    """
    Разделяет строки на последовательные группы.
    Исключённая строка завершает текущую группу.
    """
    groups = []
    current_group = []

    for line in all_lines:
        if is_line_excluded(line, excluded_bboxes):
            if current_group:
                groups.append(current_group)
                current_group = []
            continue

        current_group.append(line)

    if current_group:
        groups.append(current_group)

    return groups


 
# Определение типичного вертикального интервала
 

def calculate_average_line_spacing(lines):
    """
    Вычисляет типичный промежуток между соседними строками.
    """
    gaps = []
    for i in range(1, len(lines)):
        prev_orig = lines[i - 1].get("origin_y")
        curr_orig = lines[i].get("origin_y")
        if prev_orig is not None and curr_orig is not None:
            gap = curr_orig - prev_orig
            if gap > 0:
                gaps.append(gap)
        else:
            prev_bottom = lines[i - 1]["bbox"][3]
            curr_top = lines[i]["bbox"][1]
            gap = curr_top - prev_bottom
            if gap > 0:
                gaps.append(gap)

    return median(gaps) if gaps else 20.0


 
# Определение начала нового абзаца
 

def is_new_paragraph(line, previous_line, average_line_spacing):
    """
    Определяет, является ли текущая строка началом нового абзаца.
    """
    current_indent = (
        line["first_span_x"] - LEFT_MARGIN_PT
        if line["first_span_x"] is not None
        else 0
    )

    prev_y = previous_line.get("origin_y") or previous_line["bbox"][3]
    curr_y = line.get("origin_y") or line["bbox"][1]
    vertical_gap = curr_y - prev_y

    previous_text = previous_line["text"].strip()
    ends_with_sentence = bool(re.search(r"[.!?…:]\s*$", previous_text))

    has_expected_indent = (
        abs(current_indent - REQUIRED_INDENT) <= INDENT_TOLERANCE
    )

    # Строка имеет явный абзацный отступ
    if has_expected_indent:
        return True

    # Предыдущая строка завершилась точкой/двоеточием и увеличен вертикальный зазор
    if ends_with_sentence and vertical_gap > average_line_spacing * 1.3:
        return True

    # Перечисление (список)
    c_type = classify_line(line)
    if c_type in {"list_item", "explanation_line"}:
        return True

    return False


 
# Формирование абзацев внутри одной группы
 

def build_group_paragraphs(lines):
    """
    Разбивает одну последовательную группу строк на отдельные абзацы.
    """
    if not lines:
        return []

    paragraphs = []
    current_paragraph = [lines[0]]
    average_line_spacing = calculate_average_line_spacing(lines)

    for i in range(1, len(lines)):
        line = lines[i]
        previous_line = lines[i - 1]

        if is_new_paragraph(line, previous_line, average_line_spacing):
            paragraphs.append(current_paragraph)
            current_paragraph = []

        current_paragraph.append(line)

    if current_paragraph:
        paragraphs.append(current_paragraph)

    return paragraphs


 
# Основная функция формирования абзацев
 

def build_paragraphs(all_lines, excluded_bboxes=None):
    """
    Объединяет строки страницы в отдельные абзацы.
    """
    if excluded_bboxes is None:
        excluded_bboxes = []

    groups = split_into_groups(
        all_lines,
        excluded_bboxes,
    )

    paragraphs = []
    for group in groups:
        group_paragraphs = build_group_paragraphs(group)
        paragraphs.extend(group_paragraphs)

    return paragraphs
