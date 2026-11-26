from pathlib import Path
from profiles import get_profile, NormativeProfile

# Пути проекта

BASE_DIR = Path(__file__).resolve().parent

FONT_DIR = BASE_DIR / "fonts"
INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"

# Настройки шрифта для генерации отчетов ()

FONT_PATH = FONT_DIR / "DejaVuSans.ttf"
FONT_NAME = "DejaVuSans"
FONT_PATH_STR = str(FONT_PATH)

def validate_config():
    """Проверяет наличие файлов и папок, необходимых программе."""
    if not FONT_PATH.exists():
        raise FileNotFoundError(
            f"Не найден файл шрифта: {FONT_PATH}"
        )

    if not INPUT_DIR.exists():
        raise FileNotFoundError(
            f"Не найдена папка входных документов: {INPUT_DIR}"
        )

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# Активный нормативный профиль (по умолчанию СТО 006–2025)

ACTIVE_PROFILE: NormativeProfile = get_profile("sto_006_2025")


def set_active_profile(profile_id: str):
    """Устанавливает активный нормативный профиль."""
    global ACTIVE_PROFILE
    ACTIVE_PROFILE = get_profile(profile_id)


# Настройки проверки оформления (экспортируются из профиля)

# Шрифты
ALLOWED_BODY_FONTS = ACTIVE_PROFILE.allowed_body_fonts
ALLOWED_HEADING_FONTS = ACTIVE_PROFILE.allowed_heading_fonts
ALLOWED_TABLE_FONTS = ACTIVE_PROFILE.allowed_table_fonts
ALLOWED_REFERENCE_FONTS = ACTIVE_PROFILE.allowed_reference_fonts

# Размер шрифта основного текста
MIN_FONT_SIZE = ACTIVE_PROFILE.min_font_size
MAX_FONT_SIZE = ACTIVE_PROFILE.max_font_size

# Размер шрифта заголовков и названий таблиц
HEADING_FONT_SIZE = ACTIVE_PROFILE.heading_font_size
TABLE_TITLE_FONT_SIZE = ACTIVE_PROFILE.table_title_font_size
FONT_SIZE_TOLERANCE = ACTIVE_PROFILE.font_size_tolerance

# Поля страницы и расположение текста (в пунктах PDF)
LEFT_MARGIN_PT = ACTIVE_PROFILE.left_margin_pt
RIGHT_MARGIN_PT = ACTIVE_PROFILE.right_margin_pt
ALIGNMENT_TOLERANCE = ACTIVE_PROFILE.alignment_tolerance

# Абзацные отступы
REQUIRED_INDENT = ACTIVE_PROFILE.required_indent
INDENT_TOLERANCE = ACTIVE_PROFILE.indent_tolerance
NO_INDENT_TOLERANCE = ACTIVE_PROFILE.no_indent_tolerance

# Межстрочный интервал
LINE_SPACING_RATIO = ACTIVE_PROFILE.line_spacing_ratio
LINE_SPACING_TOLERANCE = ACTIVE_PROFILE.line_spacing_tolerance
