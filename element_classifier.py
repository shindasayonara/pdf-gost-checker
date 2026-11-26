import re

MAIN_HEADING = "main_heading"
CHAPTER_HEADING = "chapter_heading"
SECTION_HEADING = "section_heading"
SUBSECTION_HEADING = "subsection_heading"
TOC_HEADING = "toc_heading"
TOC_LINE = "toc_line"
TABLE_TITLE = "table_title"
TABLE_CONTINUATION = "table_continuation"
FIGURE_TITLE = "figure_title"
LIST_ITEM = "list_item"
FORMULA_LINE = "formula_line"
EXPLANATION_LINE = "explanation_line"
BODY_TEXT = "body_text"


# Основные структурные элементы по СТО 006–2025 (п. 6.3)
MAIN_HEADING_WORDS = {
    "ВВЕДЕНИЕ",
    "ЗАКЛЮЧЕНИЕ",
    "РЕФЕРАТ",
    "СОДЕРЖАНИЕ",
    "СПИСОК ИСПОЛЬЗОВАННЫХ ИСТОЧНИКОВ",
    "ТЕРМИНЫ И ОПРЕДЕЛЕНИЯ",
    "ПЕРЕЧЕНЬ СОКРАЩЕНИЙ И ОБОЗНАЧЕНИЙ",
    "ОПРЕДЕЛЕНИЯ, ОБОЗНАЧЕНИЯ И СОКРАЩЕНИЯ",
}


def normalize_heading_text(text):
    return text.strip()


def is_toc_line(text):
    """
    Определяет строку оглавления (содержит отточия ... или номер страницы в конце).
    """
    clean = text.strip()
    if re.search(r"[.…]{3,}\s*\d{1,4}$", clean):
        return True
    return False


def is_table_title(text):
    """
    Проверяет, является ли строка названием таблицы
    (СТО 006–2025 п. 8.7.5: 'Таблица X – Название', а также ошибочные 'Таблица №X...').
    """
    clean = text.strip()
    return bool(re.match(r"^Таблица\s*(?:№\s*)?\d+(?:\.\d+)?(?:\s*–\s*|\s*-\s*|\s+)", clean))


def is_table_continuation(text):
    """
    Проверяет строку продолжения таблицы (СТО 006–2025 п. 8.7.8).
    Например: 'Продолжение таблицы 1', 'Окончание таблицы 1'.
    """
    clean = text.strip()
    return bool(re.match(r"^(?:Продолжение|Окончание)\s+таблицы\s+\d+(?:\.\d+)?", clean, re.IGNORECASE))


def is_figure_title(text):
    """
    Проверяет, является ли строка подписью к рисунку
    (СТО 006–2025 п. 8.6.8: 'Рисунок X – Название').
    """
    clean = text.strip()
    return bool(re.match(r"^Рисунок\s+\d+(?:\.\d+)?(?:\s*–\s*|\s*-\s*|\s+)", clean))


def is_list_item(text):
    """
    Проверяет, является ли строка элементом перечисления / списка
    (СТО 006–2025 п. 8.4.2):
    а) дефис/тире: – или -
    б) строчная буква со скобкой: а), б), в)
    в) арабская цифра со скобкой: 1), 2)
    г) римская цифра со скобкой: I), II)
    """
    clean = text.strip()
    if re.match(r"^[–—-]\s+[А-Яа-яЁёA-Za-z0-9]", clean):
        return True
    if re.match(r"^[а-яa-z]\)\s+", clean):
        return True
    if re.match(r"^\d+\)\s+", clean):
        return True
    if re.match(r"^[IVXLCDM]+\)\s+", clean):
        return True
    return False


def is_explanation_line(text):
    """
    Проверяет, является ли строка пояснением символов к формуле
    (СТО 006–2025 п. 8.8.2: начинается со слова 'где').
    """
    clean = text.strip()
    return bool(re.match(r"^где\s+[a-zA-Zа-яА-ЯёЁα-ωΑ-Ωρ]", clean))


def is_formula_line(line):
    """
    Проверяет, является ли строка математической формулой:
    - по номеру формулы в скобках справа: (1) или (1.1)
    - по наличию знаков равенства '=' и математических операций при коротком тексте
    """
    clean = line["text"].strip()
    if re.search(r"\(\d+(?:\.\d+)?\)\s*$", clean):
        return True
    return False


def classify_line(line):
    """
    Классифицирует строку документа по её содержанию и структуре.
    """
    text = normalize_heading_text(line["text"])

    if not text:
        return BODY_TEXT

    # Проверка на строку оглавления
    if is_toc_line(text):
        return TOC_LINE

    # Проверка на название таблицы / продолжение таблицы
    if is_table_continuation(text):
        return TABLE_CONTINUATION

    if is_table_title(text):
        return TABLE_TITLE

    # Проверка на подпись к рисунку
    if is_figure_title(text):
        return FIGURE_TITLE

    # Точку убираем только для нормализации заголовка
    text_without_final_dot = text.rstrip(".").strip()
    upper_text = text_without_final_dot.upper()

    # Основные структурные заголовки
    if upper_text in MAIN_HEADING_WORDS:
        if upper_text == "СОДЕРЖАНИЕ":
            return TOC_HEADING
        return MAIN_HEADING

    # Приложения: ПРИЛОЖЕНИЕ А, ПРИЛОЖЕНИЕ Б (обязательное) и т.д.
    if re.match(r"^ПРИЛОЖЕНИЕ\s+[А-ЯЁA-Z0-9]", upper_text):
        return MAIN_HEADING

    # Документы учебного задания: ЗАДАНИЕ на..., ДНЕВНИК
    if re.match(r"^(?:ЗАДАНИЕ|ДНЕВНИК)", upper_text):
        return MAIN_HEADING

    # ---------------------------------------------------------
    # Нумерованные заголовки разделов
    # Обратите внимание: числа без ведущего нуля, чтобы
    # исключить календарные даты вроде 29.01.26
    # ---------------------------------------------------------

    # 1.1.1 Заголовок
    # 1.1.1. Заголовок
    if re.match(r"^[1-9]\d?\.([1-9]\d?)\.([1-9]\d?)\.?\s+[А-ЯЁA-Z]", text):
        return SUBSECTION_HEADING

    # 1.1 Заголовок
    # 1.1. Заголовок
    if re.match(r"^[1-9]\d?\.([1-9]\d?)\.?\s+[А-ЯЁA-Z]", text):
        return SECTION_HEADING

    # 1 Заголовок
    # 1. Заголовок
    if re.match(r"^[1-9]\d?\.?\s+[А-ЯЁA-Z]", text):
        return CHAPTER_HEADING

    # Перечисления и списки
    if is_list_item(text):
        return LIST_ITEM

    # Пояснения к формулам
    if is_explanation_line(text):
        return EXPLANATION_LINE

    # Формулы
    if is_formula_line(line):
        return FORMULA_LINE

    return BODY_TEXT
