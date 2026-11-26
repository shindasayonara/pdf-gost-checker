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
)

from element_classifier import is_figure_title


def find_page_images(page):
    """
    Находит все растровые изображения на странице и возвращает их bounding boxes.
    """
    image_rects = []
    try:
        images = page.get_images()
        for img in images:
            xref = img[0]
            rects = page.get_image_rects(xref)
            for r in rects:
                if r.width > 20 and r.height > 20:
                    image_rects.append(r)
    except Exception:
        pass
    return image_rects


def check_figure_caption(caption_lines, expected_center=None):
    """
    Проверяет оформление подрисуночной подписи по СТО 006–2025 (п. 8.6.8, 8.6.10).
    """
    issues = []
    if not caption_lines:
        return issues

    full_text = " ".join(l["text"] for l in caption_lines).strip()
    first_line = caption_lines[0]

    # 1. Проверка точки в конце подписи
    if full_text.endswith("."):
        issues.append(
            "В конце наименования рисунка точка не ставится (СТО 006–2025, п. 8.6.8)"
        )

    # 2. Проверка знака тире (не дефис)
    if re.search(r"^Рисунок\s+\d+(?:\.\d+)?\s+-\s+[А-ЯЁA-Z]", full_text):
        issues.append(
            "Номер рисунка и наименование должны разделяться тире «–», а не дефисом (СТО 006–2025, п. 8.6.8)"
        )

    # 3. Проверка точки после номера рисунка
    if re.search(r"^Рисунок\s+\d+(?:\.\d+)?\.\s*–", full_text):
        issues.append(
            "После номера рисунка точка не ставится (СТО 006–2025, п. 8.6.8)"
        )

    # 4. Проверка выравнивания по центру
    actual_center = (first_line["bbox"][0] + first_line["bbox"][2]) / 2
    target_center = expected_center if expected_center else (LEFT_MARGIN_PT + RIGHT_MARGIN_PT) / 2
    if abs(actual_center - target_center) > ALIGNMENT_TOLERANCE * 2.0:
        issues.append(
            f"Подпись рисунка должна располагаться в центре под иллюстрацией: "
            f"центр {actual_center:.1f}pt (ожидался ~{target_center:.1f}pt, СТО 006–2025, п. 8.6.8)"
        )

    # 5. Проверка шрифта
    for l in caption_lines:
        for span in l["spans"]:
            if span.get("is_math_symbol"):
                continue
            if span["font"] not in ALLOWED_HEADING_FONTS:
                issues.append(
                    f"Подпись к рисунку: Недопустимый шрифт {span['font']} (ожидался Times New Roman)"
                )
                break

    return issues


def check_figures(
    report_page,
    page_num,
    problems,
    problem_counter,
    all_lines,
    page_obj=None,
):
    """
    Обнаруживает иллюстрации и проверяет подрисуночные подписи по СТО 006–2025.
    Возвращает (problem_counter, figure_lines, figure_bboxes).
    """
    target_page = page_obj if page_obj is not None else report_page
    image_rects = find_page_images(target_page)

    figure_lines = []
    figure_bboxes = [list(r) for r in image_rects]

    # Находим строки с подписью к рисунку
    for i, line in enumerate(all_lines):
        text = line["text"].strip()
        if not is_figure_title(text):
            continue

        caption_group = [line]
        figure_lines.append(line)

        # Проверяем возможное многострочное продолжение
        next_idx = i + 1
        curr_line = line
        while next_idx < len(all_lines):
            next_l = all_lines[next_idx]
            y_gap = (next_l.get("origin_y") or next_l["bbox"][1]) - (curr_line.get("origin_y") or curr_line["bbox"][3])
            if 10.0 <= y_gap <= 30.0 and not next_l["text"].endswith((".", "!", "?")) and not is_figure_title(next_l["text"]):
                caption_group.append(next_l)
                figure_lines.append(next_l)
                curr_line = next_l
                next_idx += 1
            else:
                break

        # Определяем центр рисунка, если изображение найдено выше подписи
        caption_top = caption_group[0]["bbox"][1]
        associated_image = None
        for img_rect in image_rects:
            if img_rect.y1 <= caption_top + 10.0 and caption_top - img_rect.y1 <= 60.0:
                associated_image = img_rect
                break

        img_center = (associated_image.x0 + associated_image.x1) / 2 if associated_image else None
        issues = check_figure_caption(caption_group, expected_center=img_center)

        combined_bbox = [
            min(l["bbox"][0] for l in caption_group),
            min(l["bbox"][1] for l in caption_group),
            max(l["bbox"][2] for l in caption_group),
            max(l["bbox"][3] for l in caption_group),
        ]
        figure_bboxes.append(combined_bbox)

        if issues:
            highlight_rect = fitz.Rect(combined_bbox)
            report_page.draw_rect(highlight_rect, color=(1, 0, 0), width=1.5)
            report_page.insert_text(
                (highlight_rect.x1 + 5, highlight_rect.y0 + 10),
                str(problem_counter),
                fontsize=10,
                color=(1, 0, 0),
                fontname=FONT_NAME,
                fontfile=FONT_PATH_STR,
            )
            full_caption = " ".join(l["text"] for l in caption_group)
            problems.append({
                "page": page_num + 1,
                "text": full_caption[:60] + ("..." if len(full_caption) > 60 else ""),
                "issues": issues,
            })
            problem_counter += 1

    return problem_counter, figure_lines, figure_bboxes
