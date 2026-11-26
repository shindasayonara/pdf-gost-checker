import json
import re
import sqlite3
import sys
import uuid
from collections import Counter
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import config
from main import check_pdf_format
from profiles import AVAILABLE_PROFILES, NormativeProfile, get_profile
from report_generator import build_relevant_recommendations, categorize_issue

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REPORTS_DIR = config.OUTPUT_DIR / "web_reports"
UPLOADS_DIR = config.INPUT_DIR / "web_uploads"
SETTINGS_FILE = DATA_DIR / "active_settings.json"
DB_PATH = DATA_DIR / "history.db"

TARGET_MODULES = [
    "config",
    "main",
    "paragraph_checks",
    "paragraph_parser",
    "heading_checks",
    "format_checks",
    "table_checks",
    "figure_checks",
    "reference_checks",
]


def ensure_directories():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    config.validate_config()


def init_db():
    ensure_directories()
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS check_history (
                id TEXT PRIMARY KEY,
                original_filename TEXT NOT NULL,
                report_filename TEXT NOT NULL,
                profile_id TEXT NOT NULL,
                profile_name TEXT NOT NULL,
                pages_checked INTEGER NOT NULL,
                total_problems INTEGER NOT NULL,
                is_valid INTEGER NOT NULL,
                category_counts_json TEXT NOT NULL,
                recommendations_json TEXT NOT NULL,
                problems_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def sanitize_filename(filename: str) -> str:
    """Сохраняет кириллицу, латиницу, цифры и базовые разделители."""
    name = Path(filename).name
    cleaned = re.sub(r"[^\w\s\.\-\(\)а-яА-ЯёЁ]", "_", name).strip()
    return cleaned or "document.pdf"


def profile_to_dict(profile: NormativeProfile) -> dict:
    data = asdict(profile)
    for key in (
        "allowed_body_fonts",
        "allowed_heading_fonts",
        "allowed_table_fonts",
        "allowed_reference_fonts",
    ):
        data[key] = sorted(list(data[key]))
    return data


def apply_settings_to_engine(settings: dict):
    """Обновляет ACTIVE_PROFILE и пробрасывает параметры во все импортированные модули."""
    profile_id = settings.get("profile_id", "sto_006_2025")
    base_profile = get_profile(profile_id)

    def parse_fonts(value, fallback):
        if isinstance(value, list):
            items = [f.strip().lower() for f in value if f.strip()]
        else:
            items = [f.strip().lower() for f in str(value).split(",") if f.strip()]
        return set(items) if items else set(fallback)

    updated_profile = NormativeProfile(
        profile_id=profile_id,
        name=settings.get("name", base_profile.name),
        description=settings.get("description", base_profile.description),
        allowed_body_fonts=parse_fonts(
            settings.get("allowed_body_fonts"), base_profile.allowed_body_fonts
        ),
        allowed_heading_fonts=parse_fonts(
            settings.get("allowed_heading_fonts"), base_profile.allowed_heading_fonts
        ),
        allowed_table_fonts=parse_fonts(
            settings.get("allowed_table_fonts"), base_profile.allowed_table_fonts
        ),
        allowed_reference_fonts=parse_fonts(
            settings.get("allowed_reference_fonts"), base_profile.allowed_reference_fonts
        ),
        body_font_size=float(settings.get("body_font_size", base_profile.body_font_size)),
        min_font_size=float(settings.get("min_font_size", base_profile.min_font_size)),
        max_font_size=float(settings.get("max_font_size", base_profile.max_font_size)),
        heading_font_size=float(
            settings.get("heading_font_size", base_profile.heading_font_size)
        ),
        table_title_font_size=float(
            settings.get("table_title_font_size", base_profile.table_title_font_size)
        ),
        table_content_font_size=float(
            settings.get("table_content_font_size", base_profile.table_content_font_size)
        ),
        font_size_tolerance=float(
            settings.get("font_size_tolerance", base_profile.font_size_tolerance)
        ),
        left_margin_pt=float(settings.get("left_margin_pt", base_profile.left_margin_pt)),
        right_margin_pt=float(settings.get("right_margin_pt", base_profile.right_margin_pt)),
        top_margin_pt=float(settings.get("top_margin_pt", base_profile.top_margin_pt)),
        bottom_margin_pt=float(settings.get("bottom_margin_pt", base_profile.bottom_margin_pt)),
        alignment_tolerance=float(
            settings.get("alignment_tolerance", base_profile.alignment_tolerance)
        ),
        required_indent=float(settings.get("required_indent", base_profile.required_indent)),
        indent_tolerance=float(settings.get("indent_tolerance", base_profile.indent_tolerance)),
        no_indent_tolerance=float(
            settings.get("no_indent_tolerance", base_profile.no_indent_tolerance)
        ),
        line_spacing_ratio=float(
            settings.get("line_spacing_ratio", base_profile.line_spacing_ratio)
        ),
        line_spacing_tolerance=float(
            settings.get("line_spacing_tolerance", base_profile.line_spacing_tolerance)
        ),
        require_bold_headings=bool(settings.get("require_bold_headings", True)),
        prohibit_trailing_dots=bool(settings.get("prohibit_trailing_dots", True)),
        prohibit_table_number_sign=bool(settings.get("prohibit_table_number_sign", True)),
        page_number_position=settings.get(
            "page_number_position", base_profile.page_number_position
        ),
    )

    config.ACTIVE_PROFILE = updated_profile

    const_mapping = {
        "ALLOWED_BODY_FONTS": updated_profile.allowed_body_fonts,
        "ALLOWED_HEADING_FONTS": updated_profile.allowed_heading_fonts,
        "ALLOWED_TABLE_FONTS": updated_profile.allowed_table_fonts,
        "ALLOWED_REFERENCE_FONTS": updated_profile.allowed_reference_fonts,
        "MIN_FONT_SIZE": updated_profile.min_font_size,
        "MAX_FONT_SIZE": updated_profile.max_font_size,
        "HEADING_FONT_SIZE": updated_profile.heading_font_size,
        "TABLE_TITLE_FONT_SIZE": updated_profile.table_title_font_size,
        "FONT_SIZE_TOLERANCE": updated_profile.font_size_tolerance,
        "LEFT_MARGIN_PT": updated_profile.left_margin_pt,
        "RIGHT_MARGIN_PT": updated_profile.right_margin_pt,
        "ALIGNMENT_TOLERANCE": updated_profile.alignment_tolerance,
        "REQUIRED_INDENT": updated_profile.required_indent,
        "INDENT_TOLERANCE": updated_profile.indent_tolerance,
        "NO_INDENT_TOLERANCE": updated_profile.no_indent_tolerance,
        "LINE_SPACING_RATIO": updated_profile.line_spacing_ratio,
        "LINE_SPACING_TOLERANCE": updated_profile.line_spacing_tolerance,
    }

    for mod_name in TARGET_MODULES:
        mod = sys.modules.get(mod_name)
        if not mod:
            continue
        for attr, value in const_mapping.items():
            if hasattr(mod, attr):
                setattr(mod, attr, value)

    return updated_profile


def load_current_settings() -> dict:
    ensure_directories()
    if SETTINGS_FILE.exists():
        try:
            saved = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
            profile = apply_settings_to_engine(saved)
            return profile_to_dict(profile)
        except Exception:
            pass
    default_dict = profile_to_dict(get_profile("sto_006_2025"))
    apply_settings_to_engine(default_dict)
    return default_dict


def save_settings(new_settings: dict) -> dict:
    ensure_directories()
    profile = apply_settings_to_engine(new_settings)
    serialized = profile_to_dict(profile)
    SETTINGS_FILE.write_text(
        json.dumps(serialized, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return serialized


def reset_settings(profile_id: str = "sto_006_2025") -> dict:
    base = get_profile(profile_id)
    return save_settings(profile_to_dict(base))


def run_document_check(file_storage) -> dict:
    """Сохраняет загруженный PDF, выполняет проверку и записывает результат в историю."""
    init_db()
    current_settings = load_current_settings()

    original_name = sanitize_filename(file_storage.filename)
    check_id = uuid.uuid4().hex[:12]
    stem = Path(original_name).stem

    uploaded_path = UPLOADS_DIR / f"{check_id}_{original_name}"
    report_filename = f"Отчёт_{stem}_{check_id}.pdf"
    report_path = REPORTS_DIR / report_filename

    file_storage.save(uploaded_path)

    result = check_pdf_format(
        str(uploaded_path),
        str(report_path),
        return_details=True,
    )

    if not isinstance(result, dict) or not result.get("success"):
        if uploaded_path.exists():
            uploaded_path.unlink(missing_ok=True)
        error_msg = (
            result.get("error")
            if isinstance(result, dict)
            else "Не удалось прочитать PDF или в документе отсутствует текстовый слой (скан)."
        )
        return {"success": False, "error": error_msg}

    problems = result.get("problems", [])
    pages_checked = result.get("pages_checked", 0)
    is_valid = bool(result.get("is_valid", len(problems) == 0))

    category_counts = Counter()
    for p in problems:
        for iss in p.get("issues", []):
            category_counts[categorize_issue(iss)] += 1

    recommendations = build_relevant_recommendations(problems)
    created_at = datetime.now().strftime("%d.%m.%Y %H:%M:%S")

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute(
            """
            INSERT INTO check_history (
                id, original_filename, report_filename, profile_id, profile_name,
                pages_checked, total_problems, is_valid,
                category_counts_json, recommendations_json, problems_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                check_id,
                original_name,
                report_filename,
                current_settings["profile_id"],
                current_settings["name"],
                pages_checked,
                len(problems),
                1 if is_valid else 0,
                json.dumps(dict(category_counts), ensure_ascii=False),
                json.dumps(recommendations, ensure_ascii=False),
                json.dumps(problems, ensure_ascii=False),
                created_at,
            ),
        )
        conn.commit()

    return {"success": True, "check_id": check_id}


def get_check_record(check_id: str) -> dict | None:
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM check_history WHERE id = ?", (check_id,)
        ).fetchone()
        if not row:
            return None
        item = dict(row)
        item["category_counts"] = json.loads(item["category_counts_json"])
        item["recommendations"] = json.loads(item["recommendations_json"])
        item["problems"] = json.loads(item["problems_json"])
        item["report_path"] = REPORTS_DIR / item["report_filename"]
        return item


def get_all_history() -> list[dict]:
    init_db()
    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM check_history ORDER BY rowid DESC"
        ).fetchall()
        items = []
        for row in rows:
            item = dict(row)
            item["report_exists"] = (REPORTS_DIR / item["report_filename"]).exists()
            items.append(item)
        return items


def delete_history_item(check_id: str):
    record = get_check_record(check_id)
    if record:
        report_file = REPORTS_DIR / record["report_filename"]
        report_file.unlink(missing_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM check_history WHERE id = ?", (check_id,))
        conn.commit()


def clear_all_history():
    init_db()
    for pdf_file in REPORTS_DIR.glob("*.pdf"):
        pdf_file.unlink(missing_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("DELETE FROM check_history")
        conn.commit()