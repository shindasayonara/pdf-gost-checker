import pymupdf as fitz
from collections import Counter

from config import FONT_PATH_STR, FONT_NAME
from utils import write_wrapped_text


 
# Классификация ошибок по категориям
 

CATEGORY_HEADINGS = "Заголовки и структурные элементы"
CATEGORY_BODY = "Основной текст и абзацы"
CATEGORY_TABLES = "Таблицы и продолжения"
CATEGORY_FIGURES = "Иллюстрации и подписи"
CATEGORY_REFERENCES = "Список использованных источников"
CATEGORY_GENERAL = "Общее оформление"


def categorize_issue(issue_text):
    """
    Определяет тематическую категорию замечания.
    """
    text_lower = str(issue_text).lower()

    if "заголовок" in text_lower or "структурн" in text_lower or "прописными" in text_lower:
        return CATEGORY_HEADINGS
    if "таблиц" in text_lower:
        return CATEGORY_TABLES
    if "рисун" in text_lower or "иллюстрац" in text_lower:
        return CATEGORY_FIGURES
    if "источник" in text_lower or "литератур" in text_lower or "ресурс" in text_lower or "библиограф" in text_lower:
        return CATEGORY_REFERENCES
    if "абзац" in text_lower or "отступ" in text_lower or "межстрочн" in text_lower or "выравнивание" in text_lower or "шрифт" in text_lower:
        return CATEGORY_BODY

    return CATEGORY_GENERAL


 
# Генерация конкретных рекомендаций по найденным ошибкам
 

STANDARD_RECOMMENDATIONS = {
    "знак «№»": "СТО 006–2025, п. 8.7.5: Слово «Таблица» пишется с прописной буквы без знака «№», затем номер, тире и наименование (Пример: 'Таблица 1 – Название').",
    "после номера заголовка": "СТО 006–2025, п. 8.4.1: После номера раздела, подраздела, пункта и подпункта точка не ставится (Пример: '1.1 Название').",
    "после номера таблицы": "СТО 006–2025, п. 8.7.5: После номера таблицы точка не ставится (Пример: 'Таблица 2 – ...').",
    "после номера рисунка": "СТО 006–2025, п. 8.6.8: После номера рисунка точка не ставится (Пример: 'Рисунок 1 – ...').",
    "в конце наименования таблицы": "СТО 006–2025, п. 8.7.5: В конце наименования таблицы точка не ставится.",
    "в конце наименования рисунка": "СТО 006–2025, п. 8.6.8: В конце наименования рисунка точка не ставится.",
    "после заголовка не должно быть точки": "СТО 006–2025, п. 6.3, 8.3.2: Точки в конце заголовков структурных элементов и разделов не ставятся.",
    "абзацный отступ": "СТО 006–2025, п. 8.1.2: Абзацный отступ должен быть одинаковым по всему тексту — 1,25 см (35,4 pt).",
    "полужирным": "СТО 006–2025, п. 8.1.3: Полужирный шрифт применяется только для заголовков разделов, подразделов и структурных элементов.",
    "межстрочный интервал": "СТО 006–2025, п. 8.1.2: Межстрочный интервал основного текста должен быть полуторным (1.5).",
    "выравнивание по ширине": "СТО 006–2025, п. 8.1.2: Текст документа должен быть выровнен по ширине страницы (Justified).",
    "url": "ГОСТ Р 7.0.100-2018 / СТО 006–2025 Прил. Д: Для электронных ресурсов обязательно указывать URL и дату обращения.",
    "дата обращения": "СТО 006–2025 Прил. Д: Дата обращения оформляется в круглых скобках: '(дата обращения: ДД.ММ.ГГГГ)'.",
}


def build_relevant_recommendations(problems):
    """
    Формирует список рекомендаций только по тем пунктам, где реально найдены ошибки.
    """
    recs = []
    seen = set()

    for problem in problems:
        for issue in problem.get("issues", []):
            issue_str = str(issue).lower()
            for key, text in STANDARD_RECOMMENDATIONS.items():
                if key in issue_str and key not in seen:
                    recs.append(text)
                    seen.add(key)

    if not recs:
        recs.append("Все ключевые элементы оформления соответствуют СТО 006–2025 и ГОСТ.")

    return recs


 
# Формирование PDF-отчёта
 

def generate_report(report_pdf, problems, output_path):
    """
    Формирует структурированный многостраничный отчёт о нормоконтроле
    с кликабельной навигацией, статистикой и нормативными ссылками.
    """
    summary_page = report_pdf.new_page()
    page_width = summary_page.rect.width
    page_height = summary_page.rect.height

    y = 50
    spacing = 15

    # 1. Шапка отчёта
    summary_page.insert_text(
        (50, y),
        "ОТЧЁТ О ПРОВЕРКЕ ДОКУМЕНТА (СТО 006–2025 / ГОСТ)",
        fontsize=14,
        fontname=FONT_NAME,
        fontfile=FONT_PATH_STR,
        color=(0, 0, 0.5),
    )
    y += 25

    # 2. Итоговая статистика
    category_counts = Counter()
    for p in problems:
        for iss in p.get("issues", []):
            category_counts[categorize_issue(iss)] += 1

    total_issues = len(problems)
    status_text = (
        f"Требуется исправление замечаний (найдено замечаний: {total_issues})"
        if total_issues > 0
        else "Документ соответствует требованиям стандарта СТО 006–2025!"
    )
    status_color = (0.7, 0, 0) if total_issues > 0 else (0, 0.5, 0)

    summary_page.insert_text(
        (50, y),
        status_text,
        fontsize=11,
        fontname=FONT_NAME,
        fontfile=FONT_PATH_STR,
        color=status_color,
    )
    y += 20

    if category_counts:
        summary_page.insert_text(
            (50, y),
            "Распределение замечаний по категориям:",
            fontsize=10,
            fontname=FONT_NAME,
            fontfile=FONT_PATH_STR,
            color=(0.2, 0.2, 0.2),
        )
        y += 16
        for cat, count in category_counts.most_common():
            summary_page.insert_text(
                (65, y),
                f"• {cat}: {count}",
                fontsize=9.5,
                fontname=FONT_NAME,
                fontfile=FONT_PATH_STR,
                color=(0.3, 0.3, 0.3),
            )
            y += 14

    y += 15
    summary_page.draw_line((50, y), (page_width - 50, y), color=(0.8, 0.8, 0.8), width=0.8)
    y += 20

    # 3. Детальный список проблем с ссылками
    summary_page.insert_text(
        (50, y),
        "Подробный реестр замечаний:",
        fontsize=11,
        fontname=FONT_NAME,
        fontfile=FONT_PATH_STR,
        color=(0, 0, 0),
    )
    y += 20

    for i, problem in enumerate(problems, 1):
        # Проверка переполнения страницы
        if y > page_height - 90:
            summary_page = report_pdf.new_page()
            y = 50

        p_page = problem["page"]
        header_text = f"Замечание #{i} (страница {p_page})"

        # Кликабельная ссылка на страницу документа
        link_rect = fitz.Rect(50, y - 10, 260, y + 5)
        summary_page.insert_text(
            (50, y),
            header_text,
            fontsize=10.5,
            color=(0, 0.2, 0.8),
            fontname=FONT_NAME,
            fontfile=FONT_PATH_STR,
        )
        summary_page.draw_line(
            (50, y + 2),
            (220, y + 2),
            color=(0, 0.2, 0.8),
            width=0.5,
        )
        summary_page.insert_link({
            "kind": fitz.LINK_GOTO,
            "page": p_page - 1,
            "to": fitz.Point(0, 0),
            "from": link_rect,
        })
        y += spacing

        # Фрагмент текста
        summary_page, y = write_wrapped_text(
            summary_page,
            f"Фрагмент: «{problem['text']}»",
            x=60,
            y=y,
            max_width=page_width - 110,
            fontsize=9.5,
            line_spacing=13,
            color=(0.3, 0.3, 0.3),
        )

        # Список ошибок
        for issue in problem.get("issues", []):
            if isinstance(issue, list):
                for sub in issue:
                    summary_page, y = write_wrapped_text(
                        summary_page,
                        f"— {sub}",
                        x=70,
                        y=y,
                        max_width=page_width - 120,
                        fontsize=9.5,
                        line_spacing=13,
                        color=(0.8, 0, 0),
                    )
            else:
                summary_page, y = write_wrapped_text(
                    summary_page,
                    f"— {issue}",
                    x=70,
                    y=y,
                    max_width=page_width - 120,
                    fontsize=9.5,
                    line_spacing=13,
                    color=(0.8, 0, 0),
                )

        y += 6

    # 4. Рекомендации по СТО 006–2025
    if y > page_height - 120:
        summary_page = report_pdf.new_page()
        y = 50

    y += 15
    summary_page.draw_line((50, y), (page_width - 50, y), color=(0.8, 0.8, 0.8), width=0.8)
    y += 20

    summary_page.insert_text(
        (50, y),
        "Рекомендации по устранению замечаний (СТО 006–2025):",
        fontsize=11,
        fontname=FONT_NAME,
        fontfile=FONT_PATH_STR,
        color=(0, 0, 0),
    )
    y += 18

    recommendations = build_relevant_recommendations(problems)
    for rec in recommendations:
        if y > page_height - 50:
            summary_page = report_pdf.new_page()
            y = 50

        summary_page, y = write_wrapped_text(
            summary_page,
            f"• {rec}",
            x=60,
            y=y,
            max_width=page_width - 110,
            fontsize=9.5,
            line_spacing=14,
            color=(0.1, 0.1, 0.1),
        )
        y += 4

    report_pdf.save(output_path)
