from dataclasses import dataclass, field
from typing import Set


@dataclass
class NormativeProfile:
    """
    Нормативный профиль требований к оформлению документов.
    Позволяет гибко переключаться между СТО вуза, ГОСТ 7.32 и др.
    """
    profile_id: str
    name: str
    description: str

    # Шрифты
    allowed_body_fonts: Set[str] = field(default_factory=lambda: {"timesnewroman"})
    allowed_heading_fonts: Set[str] = field(default_factory=lambda: {"timesnewroman"})
    allowed_table_fonts: Set[str] = field(default_factory=lambda: {"timesnewroman"})
    allowed_reference_fonts: Set[str] = field(default_factory=lambda: {"timesnewroman"})

    # Размеры шрифтов (пт)
    body_font_size: float = 14.0
    min_font_size: float = 13.8
    max_font_size: float = 14.4
    heading_font_size: float = 14.0
    table_title_font_size: float = 14.0
    table_content_font_size: float = 12.0
    font_size_tolerance: float = 0.2

    # Поля страницы А4 (в пунктах: 1 мм ≈ 2.8346 pt)
    left_margin_pt: float = 85.0       # 30 мм
    right_margin_pt: float = 553.0     # 210 - 15 мм = 195 мм
    top_margin_pt: float = 56.7        # 20 мм
    bottom_margin_pt: float = 785.2    # 297 - 20 мм = 277 мм
    alignment_tolerance: float = 12.0

    # Абзацный отступ (1.25 см ≈ 35.4 pt)
    required_indent: float = 35.4
    indent_tolerance: float = 10.0
    no_indent_tolerance: float = 5.0

    # Межстрочный интервал
    line_spacing_ratio: float = 1.5
    line_spacing_tolerance: float = 0.2

    # Особенности нормативной базы
    require_bold_headings: bool = True
    prohibit_trailing_dots: bool = True
    prohibit_table_number_sign: bool = True     # Запрет знака «№» в названии таблицы
    page_number_position: str = "bottom_center" # "bottom_center", "top_right", etc.


# Профиль СМК СТО 006–2025 (МГУ им. Н.П. Огарёва)
PROFILE_STO_006_2025 = NormativeProfile(
    profile_id="sto_006_2025",
    name="СМК СТО 006–2025 (МГУ им. Н.П. Огарёва)",
    description="Общие требования к построению, изложению и оформлению документов учебной деятельности",
    allowed_body_fonts={"timesnewroman"},
    allowed_heading_fonts={"timesnewroman"},
    allowed_table_fonts={"timesnewroman"},
    allowed_reference_fonts={"timesnewroman"},
    body_font_size=14.0,
    required_indent=35.4,
    prohibit_table_number_sign=True,
    prohibit_trailing_dots=True,
    page_number_position="bottom_center",
)

# Профиль ГОСТ 7.32 (Отчет о научно-исследовательской работе)
PROFILE_GOST_7_32 = NormativeProfile(
    profile_id="gost_7_32",
    name="ГОСТ 7.32–2017",
    description="Отчет о научно-исследовательской работе. Структура и правила оформления",
    allowed_body_fonts={"timesnewroman"},
    allowed_heading_fonts={"timesnewroman"},
    allowed_table_fonts={"timesnewroman"},
    allowed_reference_fonts={"timesnewroman"},
    body_font_size=14.0,
    required_indent=35.4,
    prohibit_table_number_sign=True,
    prohibit_trailing_dots=True,
    page_number_position="bottom_center",
)

# Профиль ГОСТ 2.105 (ЕСКД - Общие требования к текстовым документам)
PROFILE_GOST_2_105 = NormativeProfile(
    profile_id="gost_2_105",
    name="ГОСТ 2.105–2019 (ЕСКД)",
    description="Единая система конструкторской документации. Общие требования к текстовым документам",
    allowed_body_fonts={"timesnewroman", "arial"},
    allowed_heading_fonts={"timesnewroman", "arial"},
    allowed_table_fonts={"timesnewroman", "arial"},
    allowed_reference_fonts={"timesnewroman"},
    body_font_size=14.0,
    required_indent=35.4,
    prohibit_table_number_sign=True,
    prohibit_trailing_dots=True,
    page_number_position="in_frame",
)

# Реестр доступных профилей
AVAILABLE_PROFILES = {
    "sto_006_2025": PROFILE_STO_006_2025,
    "gost_7_32": PROFILE_GOST_7_32,
    "gost_2_105": PROFILE_GOST_2_105,
}


def get_profile(profile_id: str = "sto_006_2025") -> NormativeProfile:
    """
    Возвращает нормативный профиль по идентификатору (по умолчанию СТО 006–2025).
    """
    return AVAILABLE_PROFILES.get(profile_id, PROFILE_STO_006_2025)
