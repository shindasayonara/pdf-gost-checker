import pymupdf as fitz

from config import (
    FONT_PATH_STR,
    FONT_NAME,
    INPUT_DIR,
    OUTPUT_DIR,
    validate_config,
    LEFT_MARGIN_PT,
)

from pdf_reader import extract_page_lines
from report_generator import generate_report
from format_checks import is_title_page
from heading_checks import check_headings
from reference_checks import check_references
from table_checks import check_tables
from figure_checks import check_figures
from paragraph_parser import build_paragraphs
from paragraph_checks import check_paragraph
from element_classifier import classify_line, TOC_HEADING, TOC_LINE
from utils import configure_console_encoding, safe_print

configure_console_encoding()


# Основная проверка PDF

def check_pdf_format(filePath, output_path="_formatted_report.pdf", return_details=False):
    try:
        try:
            pdf = fitz.open(filePath)
        except Exception as e:
            msg = f"Ошибка открытия PDF-файла '{filePath}': {e}"
            safe_print(f"❌ {msg}")
            if return_details:
                return {"success": False, "error": msg}
            return False

        if len(pdf) == 0:
            msg = "Документ пуст (0 страниц)."
            safe_print(f"⚠️ {msg}")
            if return_details:
                return {"success": False, "error": msg}
            return False

        # Проверка на наличие текстового слоя (защита от сканов)
        total_sample_text = sum(len(pdf[p].get_text("text").strip()) for p in range(min(5, len(pdf))))
        if total_sample_text == 0:
            msg = (
                "Документ не содержит текстового слоя "
                "(вероятно, является отсканированным изображением). "
                "Для проверки оформления требуется предварительное OCR."
            )
            safe_print(f"\n⚠️ ВНИМАНИЕ: {msg}")
            if return_details:
                return {"success": False, "error": msg}
            return False

        report_pdf = fitz.open()
        report_pdf.insert_pdf(pdf)

        problems = []
        problem_counter = 1

        in_toc_section = False
        in_reference_section = False
        in_form_section = False
        expected_ref_number = 1
        previous_page_unfinished_paragraph = False

        for page_num in range(len(pdf)):
            page = pdf[page_num]
            report_page = report_pdf[page_num]

            # Пропуск титульного листа (п. 7.1 СТО 006–2025)
            if is_title_page(page) and page_num == 0:
                continue

            all_lines = extract_page_lines(page)
            if not all_lines:
                continue

            # 1. Номера страниц

            page_number_lines = [
                line for line in all_lines
                if line.get("is_page_number")
            ]
            page_number_bboxes = [
                line["bbox"] for line in page_number_lines
            ]

            # 2. Таблицы

            problem_counter, table_lines = check_tables(
                report_page, page_num, problems, problem_counter, all_lines, page_obj=page
            )
            table_bboxes = [line["bbox"] for line in table_lines]

            # 3. Иллюстрации (рисунки, графики)

            problem_counter, figure_lines, figure_bboxes = check_figures(
                report_page, page_num, problems, problem_counter, all_lines, page_obj=page
            )

            # 4. Проверка и изоляция раздела «СОДЕРЖАНИЕ»

            toc_bboxes = []
            has_toc_heading = any(classify_line(l) == TOC_HEADING for l in all_lines)
            if has_toc_heading:
                in_toc_section = True

            if in_toc_section:
                for line in all_lines:
                    text_upper = line["text"].strip().upper().rstrip(".")
                    if text_upper in {"ВВЕДЕНИЕ", "РЕФЕРАТ"}:
                        in_toc_section = False
                        break
                    if classify_line(line) in {TOC_LINE, TOC_HEADING} or has_toc_heading:
                        toc_bboxes.append(line["bbox"])

            # 5. Список использованных источников (многостраничный)
            
            reference_bboxes = []
            has_ref_heading = any(
                line["text"].strip().upper().rstrip(".") == "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ"
                for line in all_lines
            )

            if has_ref_heading:
                in_reference_section = True
                expected_ref_number = 1

            if in_reference_section:
                for line in all_lines:
                    text_up = line["text"].strip().upper()
                    if (
                        text_up.startswith("ПРИЛОЖЕНИЕ")
                        or text_up.startswith("ЗАДАНИЕ")
                        or text_up.startswith("ДНЕВНИК")
                    ):
                        in_reference_section = False
                        break

            if in_reference_section:
                start_idx = 0
                for i, line in enumerate(all_lines):
                    if line["text"].strip().upper().rstrip(".") == "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ":
                        start_idx = i
                        break

                problem_counter, ref_lines, expected_ref_number = check_references(
                    report_page,
                    page_num,
                    problems,
                    problem_counter,
                    start_idx,
                    all_lines,
                    expected_start_number=expected_ref_number,
                )
                reference_bboxes.extend([l["bbox"] for l in ref_lines])

            # 6. Заголовки (разделы, подразделы, структурные)
            
            if any("ЗАДАНИЕ" in l["text"].strip().upper() or "ДНЕВНИК" in l["text"].strip().upper() for l in all_lines):
                in_form_section = True

            is_form_page = in_form_section

            heading_bboxes = []
            if not is_form_page:
                lines_for_headings = [
                    l for l in all_lines
                    if not any(fitz.Rect(l["bbox"]).intersects(fitz.Rect(tb)) for tb in toc_bboxes)
                    and not any(fitz.Rect(l["bbox"]).intersects(fitz.Rect(tab_b)) for tab_b in table_bboxes)
                    and not any(fitz.Rect(l["bbox"]).intersects(fitz.Rect(ref_b)) for ref_b in reference_bboxes)
                ]

                problem_counter, heading_lines = check_headings(
                    report_page, page_num, problems, problem_counter, lines_for_headings
                )
                heading_bboxes = [line["bbox"] for line in heading_lines]

            # 7. Формирование и проверка обычных абзацев
            
            excluded_bboxes = (
                table_bboxes
                + figure_bboxes
                + heading_bboxes
                + reference_bboxes
                + toc_bboxes
                + page_number_bboxes
            )

            paragraphs = build_paragraphs(
                all_lines,
                excluded_bboxes,
            )

            if not is_form_page:
                for p_idx, paragraph in enumerate(paragraphs):
                    is_continuation = False
                    if p_idx == 0 and previous_page_unfinished_paragraph:
                        first_line_text = paragraph[0]["text"].strip()
                        indent = paragraph[0]["first_span_x"] - LEFT_MARGIN_PT
                        if (first_line_text and first_line_text[0].islower()) or indent < 15.0:
                            is_continuation = True

                    result = check_paragraph(paragraph, is_page_continuation=is_continuation)

                    if result["is_valid"]:
                        continue

                    combined_bbox = result["combined_bbox"]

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
                            result["text"][:50]
                            + (
                                "..."
                                if len(result["text"]) > 50
                                else ""
                            )
                        ),
                        "issues": result["issues"],
                    })

                    problem_counter += 1

                if paragraphs:
                    last_para = paragraphs[-1]
                    last_text = last_para[-1]["text"].strip()
                    ends_sentence = bool(
                        last_text.endswith((".", "!", "?", "…", "»", ":"))
                    )
                    previous_page_unfinished_paragraph = not ends_sentence
                else:
                    previous_page_unfinished_paragraph = False
            else:
                previous_page_unfinished_paragraph = False

        generate_report(report_pdf, problems, output_path)
        total_pages = len(pdf)

        safe_print("\n=== Результаты проверки ===")
        safe_print(f"Проверено страниц: {total_pages}")

        if not problems:
            safe_print("\nДокумент полностью соответствует требованиям ГОСТ / СТО 006-2025!")
            if return_details:
                return {
                    "success": True,
                    "is_valid": True,
                    "pages_checked": total_pages,
                    "problems": [],
                    "output_path": str(output_path),
                }
            return True

        safe_print(f"\n! Найдено {len(problems)} проблемных участков:")
        for i, problem in enumerate(problems, 1):
            safe_print(f"\nПроблема #{i} (страница {problem['page']}):")
            safe_print(f"Текст: '{problem['text']}'")
            for issue in problem["issues"]:
                if isinstance(issue, list):
                    for sub_issue in issue:
                        safe_print(f"  - {sub_issue}")
                else:
                    safe_print(f"  - {issue}")

        safe_print("\nОтчёт сохранён в:", output_path)

        if return_details:
            return {
                "success": True,
                "is_valid": False,
                "pages_checked": total_pages,
                "problems": problems,
                "output_path": str(output_path),
            }
        return False

    finally:
        if "pdf" in locals():
            pdf.close()
        if "report_pdf" in locals():
            report_pdf.close()


if __name__ == "__main__":
    validate_config()

    input_pdf = INPUT_DIR / "НИР.pdf"
    output_pdf = OUTPUT_DIR / "final1.pdf"

    #input_pdf = INPUT_DIR / "example.pdf"
    #output_pdf = OUTPUT_DIR / "_formatted_report_with_chapters.pdf"

    if not input_pdf.exists():
        raise FileNotFoundError(
            f"Входной PDF не найден: {input_pdf}\n"
            "Помести документ в папку input."
        )

    check_pdf_format(
        str(input_pdf),
        str(output_pdf)
    )