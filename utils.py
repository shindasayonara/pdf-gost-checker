import re
import sys
import pymupdf as fitz

from config import FONT_PATH_STR, FONT_NAME


def configure_console_encoding():
    """
    Настраивает вывод в консоль на UTF-8 в Windows для избежания
    ошибок кодировки CP1251 при печати спецсимволов и эмодзи.
    """
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if sys.stderr and hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def safe_print(*args, **kwargs):
    """
    Безопасная печать в консоль с защитой от UnicodeEncodeError.
    """
    try:
        print(*args, **kwargs)
    except UnicodeEncodeError:
        text = " ".join(str(a) for a in args)
        encoding = getattr(sys.stdout, "encoding", "cp1251") or "cp1251"
        safe_text = text.encode(encoding, errors="replace").decode(encoding)
        print(safe_text, **kwargs)


def normalize_font_name(font_name):
    """
    Приводит внутреннее название шрифта в PDF
    к нормализованному названию семейства.
    """
    if not font_name:
        return ""

    name = font_name.lower().strip()
    name = re.sub(r"^[a-z]{6}\+", "", name)
    normalized = re.sub(r"[^a-z0-9]", "", name)

    if any(k in normalized for k in ["timesnewroman", "timesroman", "timesps", "times"]):
        return "timesnewroman"
    if "arial" in normalized:
        return "arial"
    if "calibri" in normalized:
        return "calibri"
    if any(k in normalized for k in ["courier", "consolas", "monaco", "menlo"]):
        return "couriernew"
    if any(k in normalized for k in ["symbol", "cambriamath", "msam", "msbm", "stix"]):
        return "symbol"

    return normalized


# Набор символов математических операций, греческого алфавита и спецсимволов,
# для которых допустимо использование специализированных шрифтов (SymbolMT и т.д.)
MATH_AND_SPECIAL_CHARS = set(
    "−–—×÷±∓≤≥≠≈≡∼∝∞√∛∜∫∬∭∮∂∇"
    "∈∉∋∌⊂⊃⊆⊇∪∩∧∨¬⇒⇔∀∃"
    "αβγδεζηθικλμνξοπρστυφχψω"
    "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ"
    "°′″‰℃"
)


def is_math_or_symbol_text(text):
    """
    Проверяет, состоит ли текст исключительно из математических
    или специальных символов, знаков препинания и пробелов.
    """
    clean = text.strip()
    if not clean:
        return False
    return all(ch in MATH_AND_SPECIAL_CHARS or ch in " \t-_.,;:()[]{}<>+*=/" for ch in clean)


def write_wrapped_text(
    page,
    text,
    x,
    y,
    max_width,
    fontsize=10,
    line_spacing=15,
    color=(0, 0, 0),
    bottom_margin=45,
):
    """
    Записывает текст с переносом по ширине.
    При нехватке места создаёт новую страницу.
    """
    words = str(text).split()
    lines = []
    current_line = ""

    font = fitz.Font(fontfile=FONT_PATH_STR)

    for word in words:
        candidate = f"{current_line} {word}".strip()

        if font.text_length(candidate, fontsize=fontsize) <= max_width:
            current_line = candidate
        else:
            if current_line:
                lines.append(current_line)
                current_line = word
            else:
                # Очень длинное слово: разбиваем по символам.
                fragment = ""
                for char in word:
                    if font.text_length(
                        fragment + char,
                        fontsize=fontsize,
                    ) <= max_width:
                        fragment += char
                    else:
                        if fragment:
                            lines.append(fragment)
                        fragment = char
                current_line = fragment

    if current_line:
        lines.append(current_line)

    for line in lines:
        if y + line_spacing > page.rect.height - bottom_margin:
            page = page.parent.new_page()
            y = 50

        page.insert_text(
            (x, y),
            line,
            fontsize=fontsize,
            fontname=FONT_NAME,
            fontfile=FONT_PATH_STR,
            color=color,
        )

        y += line_spacing

    return page, y
