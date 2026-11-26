import re
import pymupdf as fitz

from config import (
    FONT_NAME,
    FONT_PATH_STR,
    ALLOWED_REFERENCE_FONTS,
    MIN_FONT_SIZE,
    MAX_FONT_SIZE,
    LEFT_MARGIN_PT,
    REQUIRED_INDENT,
    INDENT_TOLERANCE,
)

from element_classifier import (
    MAIN_HEADING,
    CHAPTER_HEADING,
    SECTION_HEADING,
    classify_line,
)

# Шаблон начала библиографической записи:
# Номер (в скобках или с точкой/пробелом), после которого идет слово с заглавной буквы,
# кавычка, скобка или ключевые слова стандартов/актов.
# Это защищает от ложного срабатывания на даты (02.04.2026) или переносы страниц (54. –).
ENTRY_START_PATTERN = re.compile(
    r"^(?:\[(\d{1,4})\]|(\d{1,4})[\.\s]+)\s*([А-ЯЁA-Z«\"\[]|ГОСТ|ISO|СТО|ТУ|Патент|Закон|Приказ)",
    re.UNICODE
)


def group_reference_entries(all_lines, start_index=0):
    """
    Объединяет физические строки PDF в логические библиографические записи.
    """
    entries = []
    current_entry = None

    i = start_index if start_index >= 0 else 0

    # Если передан индекс заголовка, пропускаем сам заголовок
    if start_index >= 0 and i < len(all_lines):
        clean_first = all_lines[i]["text"].strip().upper().rstrip(".")
        if clean_first == "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ":
            i += 1

    while i < len(all_lines):
        line = all_lines[i]
        text = line["text"].strip()

        if not text or line.get("is_page_number"):
            i += 1
            continue

        # Проверка на завершение списка литературы
        upper_text = text.upper()
        if (
            upper_text in {
                "ВВЕДЕНИЕ",
                "ЗАКЛЮЧЕНИЕ",
                "РЕФЕРАТ",
                "СОДЕРЖАНИЕ",
                "ПРИЛОЖЕНИЕ",
                "ПРИЛОЖЕНИЯ",
            }
            or upper_text.startswith("ПРИЛОЖЕНИЕ")
            or upper_text.startswith("ЗАДАНИЕ")
            or upper_text.startswith("ДНЕВНИК")
            or (classify_line(line) in {CHAPTER_HEADING, SECTION_HEADING} and not ENTRY_START_PATTERN.match(text))
        ):
            break

        match = ENTRY_START_PATTERN.match(text)
        if match:
            if current_entry is not None:
                entries.append(current_entry)

            num_str = match.group(1) or match.group(2)
            current_entry = {
                "number": int(num_str),
                "lines": [line],
            }
        else:
            if current_entry is not None:
                current_entry["lines"].append(line)
            else:
                current_entry = {
                    "number": None,
                    "lines": [line],
                }

        i += 1

    if current_entry is not None:
        entries.append(current_entry)

    return entries


def classify_source_type(full_text):
    """
    Определяет тип библиографического источника по ГОСТ Р 7.0.100-2018 и СТО 006–2025.
    """
    if re.search(r"(?:Конституция|Федеральный\s+закон|Закон\s+РФ|Указ\s+Президента|Постановление\s+Правительства|Кодекс\s+РФ)", full_text, re.IGNORECASE):
        return "LEGAL_ACT"

    if re.search(r"^(?:\[\d+\]|\d+[\.\s]+)\s*(?:ГОСТ|ГОСТ\s+Р|СТО|ТУ|Патент\s+№|ISO\s+\d+)", full_text, re.IGNORECASE):
        return "STANDARD_OR_PATENT"

    if "URL:" in full_text or "http://" in full_text or "https://" in full_text or "Текст : электронный" in full_text or "Текст: электронный" in full_text:
        return "ELECTRONIC_RESOURCE"

    if " // " in full_text or " //" in full_text or "// " in full_text:
        return "ARTICLE"

    if re.search(r"(?:дис\.\s*…|автореф\.\s*дис\.|дис\.\s*канд\.|дис\.\s*д-ра)", full_text, re.IGNORECASE):
        return "DISSERTATION"

    if re.search(r"отчет\s+о\s+НИР", full_text, re.IGNORECASE):
        return "RESEARCH_REPORT"

    if re.search(r"\d{4}\b", full_text) and (re.search(r"\d+\s*с\.", full_text) or "ISBN" in full_text or ":" in full_text):
        return "BOOK"

    return "OTHER"


def validate_reference_entry(entry, expected_number):
    """
    Проверяет одну библиографическую запись по СТО 006–2025 и ГОСТ Р 7.0.100-2018.
    """
    issues = []
    lines = entry["lines"]
    full_text = " ".join(l["text"] for l in lines).strip()
    first_line = lines[0]

    # 1. Проверка нумерации (СТО 006–2025 п. 7.10.7)
    if entry["number"] is None:
        issues.append("Запись списка источников не имеет порядкового номера")
    elif expected_number is not None and entry["number"] != expected_number:
        issues.append(
            f"Нарушена последовательность нумерации: ожидался номер {expected_number}, указан {entry['number']}"
        )

    # 2. Проверка точки в конце записи
    if not full_text.endswith("."):
        issues.append(
            "В конце библиографической записи должна стоять точка (ГОСТ Р 7.0.100-2018)"
        )

    # 3. Проверка шрифта
    invalid_fonts = set()
    for l in lines:
        for span in l["spans"]:
            if span.get("is_math_symbol"):
                continue
            if span["font"] not in ALLOWED_REFERENCE_FONTS:
                invalid_fonts.add(span["font"])

    if invalid_fonts:
        issues.append(
            f"Недопустимый шрифт в записи: {', '.join(sorted(invalid_fonts))} (ожидался Times New Roman)"
        )

    # 4. Проверка размера шрифта (14pt или 12pt)
    invalid_sizes = set()
    for l in lines:
        for span in l["spans"]:
            if span.get("is_sub_or_super"):
                continue
            if not (11.8 <= span["size"] <= 14.4):
                invalid_sizes.add(span["size"])

    if invalid_sizes:
        issues.append(
            f"Неправильный размер шрифта: {', '.join(map(str, sorted(invalid_sizes)))}pt (ожидался 14pt или 12pt)"
        )

    # 5. Проверка отступа первой строки
    first_x = first_line["bbox"][0]
    first_indent = first_x - LEFT_MARGIN_PT
    if abs(first_indent - REQUIRED_INDENT) > INDENT_TOLERANCE * 1.5 and abs(first_indent) > 8.0:
        issues.append(
            f"Неверный отступ первой строки: {first_indent:.1f}pt (ожидался абзацный отступ ~{REQUIRED_INDENT:.1f}pt или 0pt)"
        )

    # 6. Определение типа источника и проверка обязательных элементов
    source_type = classify_source_type(full_text)

    if source_type == "ELECTRONIC_RESOURCE":
        if not re.search(r"URL:\s*https?://", full_text, re.IGNORECASE):
            issues.append(
                "Электронный ресурс: отсутствует или неверно указан URL (ожидалось 'URL: https://...')"
            )
        if not re.search(r"\(дата\s+обращения:\s*\d{2}\.\d{2}\.\d{4}\)", full_text, re.IGNORECASE):
            issues.append(
                "Электронный ресурс: отсутствует дата обращения (ожидалось '(дата обращения: ДД.ММ.ГГГГ)')"
            )

    elif source_type == "ARTICLE":
        if " // " not in full_text and "//" in full_text:
            issues.append(
                "Разделитель « // » перед названием журнала/сборника должен отделяться пробелами с обеих сторон"
            )
        if not re.search(r"\b(?:19|20)\d{2}\b", full_text):
            issues.append("В описании статьи не найден год издания")
        if not re.search(r"\bС\.\s*\d+", full_text) and not re.search(r"\bP\.\s*\d+", full_text):
            issues.append("В описании статьи должны быть указаны страницы (например, '– С. 45–54.')")

    elif source_type == "BOOK":
        if not re.search(r"\b(?:19|20)\d{2}\b", full_text):
            issues.append("В описании книги не найден год издания")
        if not re.search(r"\b\d+\s*с\.", full_text) and not re.search(r"\b\d+\s*p\.", full_text):
            issues.append("В описании книги должно быть указано общее количество страниц (например, '– 250 с.')")

    elif source_type == "STANDARD_OR_PATENT":
        if not re.search(r"\b(?:19|20)\d{2}\b", full_text):
            issues.append("В описании стандарта или патента не найден год")

    return issues


def check_references(
    report_page,
    page_num,
    problems,
    problem_counter,
    start_index,
    all_lines,
    expected_start_number=1,
):
    """
    Проверяет список использованных источников.
    Возвращает (problem_counter, reference_lines, next_expected_number).
    """
    entries = group_reference_entries(all_lines, start_index)
    reference_lines = []

    current_expected = expected_start_number

    for entry in entries:
        lines = entry["lines"]
        reference_lines.extend(lines)

        issues = validate_reference_entry(entry, current_expected)
        if entry["number"] is not None:
            current_expected = entry["number"] + 1
        else:
            current_expected += 1

        combined_bbox = [
            min(l["bbox"][0] for l in lines),
            min(l["bbox"][1] for l in lines),
            max(l["bbox"][2] for l in lines),
            max(l["bbox"][3] for l in lines),
        ]

        if issues:
            report_page.draw_rect(
                fitz.Rect(combined_bbox),
                color=(1, 0, 0),
                width=1.5,
            )

            report_page.insert_text(
                (
                    combined_bbox[2] + 5,
                    combined_bbox[1] + 10,
                ),
                str(problem_counter),
                fontsize=10,
                color=(1, 0, 0),
                fontname=FONT_NAME,
                fontfile=FONT_PATH_STR,
            )

            full_text = " ".join(l["text"] for l in lines).strip()
            problems.append({
                "page": page_num + 1,
                "text": (
                    full_text[:60]
                    + ("..." if len(full_text) > 60 else "")
                ),
                "issues": issues,
            })

            problem_counter += 1

    return problem_counter, reference_lines, current_expected
