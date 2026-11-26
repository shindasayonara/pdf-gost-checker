import re
import pymupdf as fitz

from config import (
    FONT_NAME,
    FONT_PATH_STR,
    ALLOWED_HEADING_FONTS,
    HEADING_FONT_SIZE,
    FONT_SIZE_TOLERANCE,
    LEFT_MARGIN_PT,
    RIGHT_MARGIN_PT,
    ALIGNMENT_TOLERANCE,
    REQUIRED_INDENT,
)

from element_classifier import (
    classify_line,
    MAIN_HEADING,
    CHAPTER_HEADING,
    SECTION_HEADING,
    SUBSECTION_HEADING,
    BODY_TEXT,
    TOC_HEADING,
)

# Получение информации о нумерации заголовка

def get_numbering_info(text):
    match = re.match(
        r"^(\d+(?:\.\d+)*)(\.)?\s+(.+)$",
        text.strip(),
    )

    if not match:
        return None

    return {
        "number": match.group(1),
        "has_trailing_dot": match.group(2) is not None,
        "title": match.group(3).strip(),
    }

# Проверка шрифта заголовка

def check_heading_fonts(lines):
    invalid_fonts = []
    for line in lines:
        for span in line["spans"]:
            if span.get("is_math_symbol"):
                continue
            if span["font"] not in ALLOWED_HEADING_FONTS:
                invalid_fonts.append(span["font"])
    return sorted(set(invalid_fonts))

# Проверка размера шрифта заголовка

def check_heading_size(lines):
    for line in lines:
        for span in line["spans"]:
            if span.get("is_sub_or_super"):
                continue
            if abs(span["size"] - HEADING_FONT_SIZE) > FONT_SIZE_TOLERANCE:
                return False
    return True

# Проверка жирности заголовка

def check_heading_bold(lines, should_be_bold):
    for line in lines:
        for span in line["spans"]:
            if span.get("is_sub_or_super"):
                continue
            if should_be_bold and not span["is_bold"]:
                return False
            if not should_be_bold and span["is_bold"]:
                return False
    return True

# Проверка центрирования основного заголовка

def check_main_heading_alignment(line):
    expected_center = (LEFT_MARGIN_PT + RIGHT_MARGIN_PT) / 2
    actual_center = (line["bbox"][0] + line["bbox"][2]) / 2

    alignment_ok = (
        abs(actual_center - expected_center)
        <= ALIGNMENT_TOLERANCE * 1.5
    )

    return (
        alignment_ok,
        actual_center,
        expected_center,
    )

# Проверка расположения нумерованного заголовка

def check_numbered_heading_alignment(first_line):
    expected_left = LEFT_MARGIN_PT + REQUIRED_INDENT
    actual_left = first_line["bbox"][0]

    alignment_ok = (
        abs(actual_left - expected_left)
        <= ALIGNMENT_TOLERANCE
    )

    return alignment_ok, expected_left

# Сборка многострочных заголовков

def collect_multiline_headings(all_lines):
    """
    Группирует строки заголовков, если заголовок занимает несколько строк.
    Возвращает список кортежей (heading_type, [lines_in_heading]).
    """
    headings = []
    consumed_indices = set()

    for i, line in enumerate(all_lines):
        if i in consumed_indices:
            continue

        h_type = classify_line(line)
        if h_type not in {
            MAIN_HEADING,
            CHAPTER_HEADING,
            SECTION_HEADING,
            SUBSECTION_HEADING,
            TOC_HEADING,
        }:
            continue

        group = [line]
        consumed_indices.add(i)

        # Проверяем последующие строки на предмет продолжения заголовка
        current_line = line
        next_idx = i + 1

        while next_idx < len(all_lines):
            next_line = all_lines[next_idx]

            # Если следующая строка — номер страницы, пропускаем
            if next_line.get("is_page_number"):
                next_idx += 1
                continue

            # Расстояние между строками
            curr_y = current_line.get("origin_y") or current_line["bbox"][3]
            next_y = next_line.get("origin_y") or next_line["bbox"][1]
            y_gap = next_y - curr_y

            # Заголовок продолжается, если:
            # - шрифт одинаковый
            # - жирность совпадает
            # - y_gap в пределах полуторного межстрочного интервала (15–30 pt)
            # - строка не является новым заголовком, таблицей, списком
            next_classification = classify_line(next_line)
            is_continuation = (
                next_line["is_bold"] == line["is_bold"]
                and 10.0 <= y_gap <= 32.0
                and next_classification == BODY_TEXT
                and not current_line["text"].rstrip().endswith((".", "!", "?"))
            )

            if is_continuation:
                group.append(next_line)
                consumed_indices.add(next_idx)
                current_line = next_line
                next_idx += 1
            else:
                break

        headings.append((h_type, group))

    return headings

# Основная проверка заголовков

def check_headings(
    report_page,
    page_num,
    problems,
    problem_counter,
    all_lines,
):
    heading_lines = []
    heading_groups = collect_multiline_headings(all_lines)

    for heading_type, group in heading_groups:
        first_line = group[0]
        full_text = " ".join(l["text"] for l in group).strip()

        combined_bbox = [
            min(l["bbox"][0] for l in group),
            min(l["bbox"][1] for l in group),
            max(l["bbox"][2] for l in group),
            max(l["bbox"][3] for l in group),
        ]

        issues = []

        # 1. Проверка шрифта

        invalid_fonts = check_heading_fonts(group)
        if invalid_fonts:
            issues.append(
                "Заголовок: Недопустимые шрифты: "
                f"{', '.join(invalid_fonts)} (ожидался Times New Roman)"
            )

        # 2. Проверка размера шрифта

        if not check_heading_size(group):
            sizes = sorted({
                s["size"] for l in group for s in l["spans"]
                if not s.get("is_sub_or_super")
            })
            issues.append(
                "Заголовок: Неправильный размер шрифта: "
                f"{', '.join(map(str, sizes))}pt (ожидался 14pt)"
            )

        # 3. Проверка полужирного начертания
        # (По СТО 006–2025 п. 8.1.3 полужирный только для заголовков)

        should_be_bold = heading_type in {
            MAIN_HEADING,
            CHAPTER_HEADING,
            SECTION_HEADING,
            SUBSECTION_HEADING,
            TOC_HEADING,
        }

        if not check_heading_bold(group, should_be_bold):
            if should_be_bold:
                issues.append(
                    "Заголовок должен быть напечатан полужирным шрифтом (СТО 006–2025, п. 6.3, 8.3.2)"
                )
            else:
                issues.append(
                    "Заголовок данного уровня должен быть напечатан обычным шрифтом"
                )

        # 4. Проверка основного структурного заголовка

        if heading_type in {MAIN_HEADING, TOC_HEADING}:
            clean_text = full_text.rstrip(".").strip()

            if full_text.endswith("."):
                issues.append(
                    "После заголовка не должно быть точки (СТО 006–2025, п. 6.3)"
                )

            # Проверка регистра (ПРОПИСНЫЕ БУКВЫ)
            # Приложения: "ПРИЛОЖЕНИЕ А (обязательное)"
            if not full_text.startswith("ПРИЛОЖЕНИЕ"):
                if clean_text != clean_text.upper():
                    issues.append(
                        "Основной заголовок должен быть напечатан прописными буквами (СТО 006–2025, п. 6.3)"
                    )

            # Проверка выравнивания по центру
            alignment_ok, actual_center, expected_center = check_main_heading_alignment(first_line)
            if not alignment_ok:
                issues.append(
                    "Заголовок не выровнен по центру: "
                    f"центр заголовка {actual_center:.1f}pt "
                    f"(ожидался центр ~{expected_center:.1f}pt, СТО 006–2025, п. 6.3)"
                )

        # 5. Проверка нумерованного заголовка (разделы, подразделы)

        else:
            numbering_info = get_numbering_info(full_text)

            if numbering_info is not None:
                if numbering_info["has_trailing_dot"]:
                    issues.append(
                        "После номера заголовка не должно быть точки (СТО 006–2025, п. 8.4.1)"
                    )

                if numbering_info["title"].endswith("."):
                    issues.append(
                        "После текста заголовка не должно быть точки (СТО 006–2025, п. 8.3.2)"
                    )

            alignment_ok, expected_left = check_numbered_heading_alignment(first_line)
            if not alignment_ok:
                issues.append(
                    "Заголовок: Неверный отступ первой строки, "
                    f"левая граница {first_line['bbox'][0]:.1f}pt "
                    f"(ожидался абзацный отступ ~{expected_left:.1f}pt, СТО 006–2025, п. 8.3.2)"
                )

        # Фиксация ошибок в отчёте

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

            problems.append({
                "page": page_num + 1,
                "text": (
                    full_text[:60]
                    + ("..." if len(full_text) > 60 else "")
                ),
                "issues": issues,
            })

            problem_counter += 1

        heading_lines.extend(group)

    return problem_counter, heading_lines
