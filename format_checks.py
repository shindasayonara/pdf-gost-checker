from config import (
    LEFT_MARGIN_PT,
    RIGHT_MARGIN_PT,
    ALIGNMENT_TOLERANCE,
    REQUIRED_INDENT,
    LINE_SPACING_RATIO,
    LINE_SPACING_TOLERANCE,
)

from element_classifier import classify_line, LIST_ITEM, EXPLANATION_LINE

# Проверка межстрочного интервала

def check_line_spacing(paragraph):
    """
    Проверяет межстрочный интервал по расстоянию между базовыми линиями.
    СТО 006–2025 п. 8.1.2: полуторный межстрочный интервал.
    """
    if len(paragraph) < 2:
        return True

    ratios = []

    for i in range(1, len(paragraph)):
        previous_line = paragraph[i - 1]
        current_line = paragraph[i]

        previous_origin = previous_line.get("origin_y")
        current_origin = current_line.get("origin_y")

        previous_height = previous_line.get("line_height")
        current_height = current_line.get("line_height")

        if (
            previous_origin is None
            or current_origin is None
            or previous_height is None
            or current_height is None
        ):
            continue

        average_height = (previous_height + current_height) / 2
        if average_height <= 0:
            return False

        baseline_distance = current_origin - previous_origin
        if baseline_distance <= 0:
            return False

        ratio = baseline_distance / average_height
        ratios.append(ratio)

    if not ratios:
        return True

    min_ratio = LINE_SPACING_RATIO - LINE_SPACING_TOLERANCE
    max_ratio = LINE_SPACING_RATIO + LINE_SPACING_TOLERANCE
    measurement_tolerance = 0.1

    return all(
        min_ratio - measurement_tolerance <= ratio <= max_ratio + measurement_tolerance
        for ratio in ratios
    )

# Проверка выравнивания

def check_alignment(
    paragraph,
    left_margin=LEFT_MARGIN_PT,
    right_margin=RIGHT_MARGIN_PT,
    tolerance=ALIGNMENT_TOLERANCE * 1.5,
):
    """
    Проверяет расположение строк абзаца относительно полей страницы.
    СТО 006–2025 п. 8.1.2: выравнивание по ширине страницы.
    """
    if not paragraph:
        return True, []

    alignment_ok = True
    alignment_issues = []

    # Определяем, является ли абзац списком или пояснением к формуле
    first_type = classify_line(paragraph[0])
    is_list_or_explanation = first_type in {LIST_ITEM, EXPLANATION_LINE}

    for i, line in enumerate(paragraph):
        left_x = line["bbox"][0]
        right_x = line["bbox"][2]

        # Для списков и пояснений допускается отступ на каждой строке
        if is_list_or_explanation:
            expected_left = left_margin + REQUIRED_INDENT
        else:
            expected_left = left_margin + (REQUIRED_INDENT if i == 0 else 0)

        is_last_line = (i == len(paragraph) - 1)

        # Проверка левого края
        if abs(left_x - expected_left) > tolerance and abs(left_x - left_margin) > tolerance:
            alignment_ok = False
            alignment_issues.append(
                f"Строка {i + 1}: левая граница {left_x:.1f}pt (ожидалось ~{expected_left:.1f}pt)"
            )

        # Проверка правого края (последняя строка абзаца не растягивается)
        if not is_last_line and not is_list_or_explanation:
            if abs(right_x - right_margin) > tolerance:
                alignment_ok = False
                alignment_issues.append(
                    f"Строка {i + 1}: правая граница {right_x:.1f}pt (ожидалось ~{right_margin:.1f}pt)"
                )

    return alignment_ok, alignment_issues

# Определение титульной страницы

def is_title_page(page):
    """
    Проверяет, является ли страница титульной или бланком задания.
    """
    KEYWORDS = [
        "Министерство науки и высшего образования",
        "МОРДОВСКИЙ ГОСУДАРСТВЕННЫЙ УНИВЕРСИТЕТ",
        "ФГБОУ ВО «МГУ им. Н.П. Огарёва»",
        "ФГБОУ ВО «МГУ им. Н. П. Огарёва»",
        "ВЫПУСКНАЯ КВАЛИФИКАЦИОННАЯ РАБОТА",
        "КУРСОВАЯ РАБОТА",
        "КУРСОВОЙ ПРОЕКТ",
        "ДИПЛОМНЫЙ ПРОЕКТ",
        "ДИПЛОМНАЯ РАБОТА",
        "МАГИСТЕРСКАЯ ДИССЕРТАЦИЯ",
        "ОТЧЕТ О НАУЧНО-ИССЛЕДОВАТЕЛЬСКОЙ РАБОТЕ",
        "ОТЧЕТ О ПРАКТИКЕ",
        "ОТЧЁТ О ПРАКТИКЕ",
        "ЗАДАНИЕ НА ВЫПУСКНУЮ КВАЛИФИКАЦИОННУЮ",
        "ЗАДАНИЕ НА КУРСОВУЮ",
    ]

    text = page.get_text("text").lower()
    return any(keyword.lower() in text for keyword in KEYWORDS)
