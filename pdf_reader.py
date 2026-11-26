import re
from statistics import median
from collections import Counter

from utils import (
    normalize_font_name,
    is_math_or_symbol_text,
)

BOLD_FLAG = 16
ITALIC_FLAG = 2

# Допустимое различие вертикальных координат фрагментов,
# которые считаются находящимися на одной визуальной строке.
VISUAL_LINE_Y_TOLERANCE = 2.5


 
# Объединение текста спанов без лишних пробелов
 

def join_spans_text(spans):
    """
    Интеллектуально объединяет текст спанов в единую строку,
    предотвращая появление лишних пробелов внутри слов и
    корректно расставляя пробелы между словами по координатам.
    """
    if not spans:
        return ""

    parts = []

    for i, span in enumerate(spans):
        text = span["text"]
        if not text:
            continue

        if i == 0:
            parts.append(text)
            continue

        prev_span = spans[i - 1]
        prev_text = prev_span["text"]

        # Если в конце предыдущего или начале текущего спана уже есть пробел
        has_space = prev_text.endswith(" ") or text.startswith(" ")

        # Расстояние между текущим и предыдущим спаном по оси X
        gap = span["bbox"][0] - prev_span["bbox"][2]

        curr_stripped = text.strip()
        prev_stripped = prev_text.strip()

        # Символы, перед которыми пробел обычно не ставится
        no_space_before = (
            curr_stripped
            and curr_stripped[0] in ".,;:!?)]»%”°′″"
        )

        # Символы, после которых пробел обычно не ставится
        no_space_after = (
            prev_stripped
            and prev_stripped[-1] in "([«“"
        )

        # Перенос через дефис внутри слова
        ends_with_hyphen = (
            prev_stripped
            and prev_stripped.endswith(("-", "–"))
            and not prev_text.endswith(" ")
        )

        if has_space:
            # Убеждаемся, что перед знаками препинания нет лишнего пробела
            if no_space_before:
                if parts and parts[-1].endswith(" "):
                    parts[-1] = parts[-1].rstrip()
                parts.append(text.lstrip())
            else:
                if parts and not parts[-1].endswith(" ") and not text.startswith(" "):
                    parts.append(" ")
                parts.append(text)
        else:
            # Пробела не было в тексте спана — проверяем геометрический зазор
            if no_space_before or no_space_after or ends_with_hyphen:
                parts.append(text)
            elif gap >= 1.8:
                # Зазор больше порога (характерная ширина пробела для 12-14pt шрифта)
                parts.append(" " + text)
            else:
                # Части одного слова или плотный кернинг
                parts.append(text)

    full_text = "".join(parts).strip()
    # Сжимаем возможные множественные пробелы
    return re.sub(r"[ \t]+", " ", full_text)


 
# Вычисление доминирующих параметров строки и фильтрация индексов
 

def analyze_spans_meta(spans):
    """
    Определяет доминирующий размер шрифта, базовую линию,
    а также помечает подстрочные, надстрочные знаки и спецсимволы.
    """
    if not spans:
        return 14.0, None, set(), set()

    # Оценка доминирующего размера шрифта по количеству символов
    size_counter = Counter()
    origin_y_list = []

    for span in spans:
        char_count = len(span["text"].strip())
        if char_count > 0:
            size_counter[span["size"]] += char_count
            if span.get("origin") is not None:
                origin_y_list.append(span["origin"][1])

    dominant_size = (
        size_counter.most_common(1)[0][0]
        if size_counter
        else spans[0]["size"]
    )

    dominant_origin_y = (
        median(origin_y_list)
        if origin_y_list
        else (spans[0]["origin"][1] if spans[0].get("origin") else None)
    )

    base_sizes = set()
    base_fonts = set()
    all_sizes = set()
    all_fonts = set()

    for span in spans:
        span_text = span["text"].strip()
        if not span_text:
            continue

        size = span["size"]
        font = span["font"]
        origin = span.get("origin")

        all_sizes.add(size)
        all_fonts.add(font)

        # Проверка на надстрочный или подстрочный индекс:
        # 1) размер заметно меньше доминирующего (например, степень 2 в м²)
        # 2) смещение базовой линии относительно строки
        is_sub_or_super = False
        if dominant_size > 0 and size <= dominant_size * 0.85:
            is_sub_or_super = True
        elif dominant_origin_y is not None and origin is not None:
            if abs(origin[1] - dominant_origin_y) >= 2.0 and size < dominant_size:
                is_sub_or_super = True

        span["is_sub_or_super"] = is_sub_or_super

        # Проверка на изолированный математический символ
        is_symbol = (
            font == "symbol"
            or is_math_or_symbol_text(span_text)
        )
        span["is_math_symbol"] = is_symbol

        # Для валидации основного кегля и шрифта строки
        # не учитываем мелкие индексы и изолированные мат. знаки
        if not is_sub_or_super:
            base_sizes.add(size)
        if not is_symbol:
            base_fonts.add(font)

    # Если все спаны строки оказались индексами или спецсимволами, сохраняем исходные
    if not base_sizes:
        base_sizes = set(all_sizes)
    if not base_fonts:
        base_fonts = set(all_fonts)

    return dominant_size, dominant_origin_y, base_sizes, base_fonts


 
# Создание строки из span'ов
 

def build_line_from_spans(spans, page_height=842.0):
    """
    Формирует единую структуру строки из списка содержательных span'ов.
    """
    if not spans:
        return None

    # Сортируем спаны слева направо
    spans = sorted(
        spans,
        key=lambda span: span["bbox"][0],
    )

    line_text = join_spans_text(spans)
    if not line_text:
        return None

    (
        dominant_size,
        dominant_origin_y,
        base_sizes,
        base_fonts,
    ) = analyze_spans_meta(spans)

    x0 = min(span["bbox"][0] for span in spans)
    y0 = min(span["bbox"][1] for span in spans)
    x1 = max(span["bbox"][2] for span in spans)
    y1 = max(span["bbox"][3] for span in spans)

    bbox = (x0, y0, x1, y1)

    first_span_x = spans[0]["bbox"][0]

    # Считаем строку жирной, только если её основные (не индексные) спаны жирные
    non_index_spans = [s for s in spans if not s.get("is_sub_or_super")]
    if not non_index_spans:
        non_index_spans = spans

    is_bold = any(span["is_bold"] for span in non_index_spans)
    is_italic = any(
        bool(span.get("flags", 0) & ITALIC_FLAG)
        for span in non_index_spans
    )

    # Проверка: является ли строка номером страницы
    # Расположен в верхнем (y1 <= 80) или нижнем (y0 >= page_height - 85) поле
    is_page_number = False
    page_num_val = None
    num_match = re.match(r"^[—–-]?\s*(\d{1,4})\s*[—–-]?$", line_text)
    if num_match:
        is_in_margin = (y1 <= 80.0) or (y0 >= page_height - 85.0)
        if is_in_margin:
            is_page_number = True
            page_num_val = int(num_match.group(1))

    return {
        "text": line_text,
        "fonts": base_fonts,
        "all_fonts": {s["font"] for s in spans},
        "sizes": base_sizes,
        "all_sizes": {s["size"] for s in spans},
        "dominant_size": dominant_size,
        "spans": spans,
        "bbox": bbox,
        "origin_y": dominant_origin_y,
        "first_span_x": first_span_x,
        "line_height": abs(y1 - y0),
        "is_bold": is_bold,
        "is_italic": is_italic,
        "is_page_number": is_page_number,
        "page_num_val": page_num_val,
    }


 
# Проверка принадлежности к одной визуальной строке
 

def is_same_visual_line(
    line_a,
    line_b,
    tolerance=VISUAL_LINE_Y_TOLERANCE,
):
    """
    Определяет, находятся ли две строки PyMuPDF
    на одной визуальной горизонтали (по базовой линии или центру bbox).
    """
    origin_a = line_a.get("origin_y")
    origin_b = line_b.get("origin_y")

    if origin_a is not None and origin_b is not None:
        return abs(origin_a - origin_b) <= tolerance

    center_a = (line_a["bbox"][1] + line_a["bbox"][3]) / 2
    center_b = (line_b["bbox"][1] + line_b["bbox"][3]) / 2
    return abs(center_a - center_b) <= tolerance


 
# Объединение фрагментов одной визуальной строки
 

def merge_visual_lines(lines, page_height=842.0):
    """
    Объединяет строки PyMuPDF, которые фактически являются
    фрагментами одной визуальной строки документа.
    """
    if not lines:
        return []

    lines = sorted(
        lines,
        key=lambda line: (
            line["origin_y"] if line.get("origin_y") is not None else line["bbox"][1],
            line["bbox"][0],
        ),
    )

    groups = []

    for line in lines:
        matched_group = None

        for group in groups:
            reference_line = group[0]
            if is_same_visual_line(reference_line, line):
                matched_group = group
                break

        if matched_group is None:
            groups.append([line])
        else:
            matched_group.append(line)

    merged_lines = []

    for group in groups:
        combined_spans = []
        for line in group:
            combined_spans.extend(line["spans"])

        merged_line = build_line_from_spans(
            combined_spans,
            page_height=page_height,
        )

        if merged_line is not None:
            merged_lines.append(merged_line)

    merged_lines.sort(
        key=lambda line: (
            line["origin_y"] if line.get("origin_y") is not None else line["bbox"][1],
            line["bbox"][0],
        )
    )

    return merged_lines


 
# Извлечение строк страницы
 

def extract_page_lines(page):
    """
    Извлекает текстовые элементы страницы PDF и приводит
    фрагменты PyMuPDF к визуальным строкам документа.
    """
    page_height = page.rect.height
    blocks = page.get_text("dict")["blocks"]

    raw_lines = []

    for block in blocks:
        if "lines" not in block:
            continue

        for line in block["lines"]:
            spans = []

            for span in line["spans"]:
                span_text = span["text"]
                if not span_text.strip():
                    continue

                font = normalize_font_name(span["font"])
                size = round(span["size"], 1)
                is_bold = bool(span["flags"] & BOLD_FLAG)

                spans.append({
                    "text": span_text,
                    "font": font,
                    "raw_font": span["font"],
                    "size": size,
                    "is_bold": is_bold,
                    "bbox": span["bbox"],
                    "origin": span.get("origin"),
                    "flags": span["flags"],
                })

            if not spans:
                continue

            raw_line = build_line_from_spans(spans, page_height=page_height)
            if raw_line is not None:
                raw_lines.append(raw_line)

    return merge_visual_lines(raw_lines, page_height=page_height)
