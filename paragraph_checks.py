from config import (
    ALLOWED_BODY_FONTS,
    MIN_FONT_SIZE,
    MAX_FONT_SIZE,
    LEFT_MARGIN_PT,
    RIGHT_MARGIN_PT,
    REQUIRED_INDENT,
    INDENT_TOLERANCE,
    NO_INDENT_TOLERANCE,
)

from format_checks import (
    check_line_spacing,
    check_alignment,
)

from element_classifier import classify_line, LIST_ITEM, EXPLANATION_LINE

# Проверка обычного абзаца

def check_paragraph(paragraph, is_page_continuation=False):
    """
    Проверяет один обычный абзац документа по СТО 006–2025 (п. 8.1).
    Параметр is_page_continuation=True указывает, что абзац начался
    на предыдущей странице и на текущей странице продолжается (без отступа первой строки).
    """
    text_parts = []
    fonts = set()
    sizes = set()

    combined_bbox = None
    first_span_x = None
    indents = []

    first_line_type = classify_line(paragraph[0])
    is_list = first_line_type == LIST_ITEM
    is_explanation = first_line_type == EXPLANATION_LINE

    for i, line in enumerate(paragraph):
        if combined_bbox is None:
            combined_bbox = list(line["bbox"])
        else:
            combined_bbox[0] = min(combined_bbox[0], line["bbox"][0])
            combined_bbox[1] = min(combined_bbox[1], line["bbox"][1])
            combined_bbox[2] = max(combined_bbox[2], line["bbox"][2])
            combined_bbox[3] = max(combined_bbox[3], line["bbox"][3])

        line_text = line["text"].strip()
        if line_text:
            text_parts.append(line_text)

        fonts.update(line.get("fonts", set()))
        sizes.update(line.get("sizes", set()))

        if line["first_span_x"] is not None:
            indent = line["first_span_x"] - LEFT_MARGIN_PT
            indents.append(indent)
            if i == 0:
                first_span_x = line["first_span_x"]

    text = " ".join(text_parts).strip()

    if not text or first_span_x is None:
        return {
            "is_valid": True,
            "text": text,
            "fonts": fonts,
            "sizes": sizes,
            "combined_bbox": combined_bbox,
            "issues": [],
        }

     
    # 1. Проверка шрифта
     
    invalid_fonts = sorted(
        font for font in fonts
        if font not in ALLOWED_BODY_FONTS and font != "symbol"
    )
    font_ok = not invalid_fonts

     
    # 2. Проверка размера шрифта
     
    invalid_sizes = sorted(
        size for size in sizes
        if (size < MIN_FONT_SIZE or size > MAX_FONT_SIZE)
    )
    size_ok = not invalid_sizes

     
    # 3. Проверка абзацных отступов
     
    indent_ok = True
    indent_issues = []

    if indents:
        first_indent = indents[0]

        if is_page_continuation:
            # Для продолжения абзаца на новой странице отступа первой строки быть НЕ должно
            if abs(first_indent) > NO_INDENT_TOLERANCE * 2.0:
                indent_ok = False
                indent_issues.append(
                    f"Продолжение абзаца с предыдущей страницы должно начинаться от левого края: "
                    f"отступ {first_indent:.1f}pt (ожидался 0pt)"
                )
        else:
            # Обычный новый абзац — требуется отступ 1.25 см (~35.4pt)
            if abs(first_indent - REQUIRED_INDENT) > INDENT_TOLERANCE * 1.5:
                indent_ok = False
                indent_issues.append(
                    f"Абзацный отступ первой строки: {first_indent:.1f}pt "
                    f"(ожидался ~{REQUIRED_INDENT:.1f}pt, СТО 006–2025, п. 8.1.2)"
                )

        # Проверка отступов последующих строк
        if not is_list:
            incorrect_indents = []
            start_idx = 1
            for line_number, indent in enumerate(indents[start_idx:], start=start_idx + 1):
                if abs(indent) > NO_INDENT_TOLERANCE * 2.0:
                    incorrect_indents.append((line_number, indent))

            if incorrect_indents:
                indent_ok = False
                indent_values = [item[1] for item in incorrect_indents]
                indent_issues.append(
                    f"Неправильный отступ последующих строк: "
                    f"{min(indent_values):.1f}–{max(indent_values):.1f}pt (ожидался 0pt)"
                )

     
    # 4. Проверка межстрочного интервала
     
    line_spacing_ok = check_line_spacing(paragraph)

     
    # 5. Проверка выравнивания
     
    alignment_ok, alignment_issues = check_alignment(
        paragraph,
        LEFT_MARGIN_PT,
        RIGHT_MARGIN_PT,
    )

    is_valid = all([
        font_ok,
        size_ok,
        indent_ok,
        line_spacing_ok,
        alignment_ok,
    ])

    issues = []

    if not font_ok:
        issues.append(
            f"Недопустимый шрифт: {', '.join(invalid_fonts)} (ожидался Times New Roman, СТО 006–2025, п. 8.1.2)"
        )

    if not size_ok:
        sizes_str = ", ".join(f"{size:.1f}pt" for size in invalid_sizes)
        issues.append(
            f"Недопустимый размер шрифта: {sizes_str} (ожидался 14pt, СТО 006–2025, п. 8.1.2)"
        )

    if not indent_ok:
        issues.extend(indent_issues)

    if not line_spacing_ok:
        issues.append(
            "Неверный межстрочный интервал (ожидался полуторный, СТО 006–2025, п. 8.1.2)"
        )

    if not alignment_ok:
        issues.extend(alignment_issues)

    return {
        "is_valid": is_valid,
        "text": text,
        "fonts": fonts,
        "sizes": sizes,
        "combined_bbox": combined_bbox,
        "issues": issues,
    }
