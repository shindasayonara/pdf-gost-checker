from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from checker_service import (
    REPORTS_DIR,
    clear_all_history,
    delete_history_item,
    get_all_history,
    get_check_record,
    init_db,
    load_current_settings,
    reset_settings,
    run_document_check,
    save_settings,
)
from profiles import AVAILABLE_PROFILES

app = Flask(__name__)
app.secret_key = "gost-pdf-guard-local-secret-key"
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024  # до 64 МБ на файл

init_db()
load_current_settings()


@app.route("/", methods=["GET"])
def index():
    settings = load_current_settings()
    history_count = len(get_all_history())
    return render_template(
        "index.html",
        settings=settings,
        history_count=history_count,
    )


@app.route("/upload", methods=["POST"])
def upload_document():
    if "document" not in request.files:
        flash("Файл не выбран.", "error")
        return redirect(url_for("index"))

    file = request.files["document"]
    if not file or not file.filename:
        flash("Пожалуйста, выберите PDF-файл для проверки.", "error")
        return redirect(url_for("index"))

    if not file.filename.lower().endswith(".pdf"):
        flash("Поддерживаются только документы в формате PDF (.pdf).", "error")
        return redirect(url_for("index"))

    result = run_document_check(file)
    if not result.get("success"):
        flash(result.get("error", "Ошибка при проверке документа."), "error")
        return redirect(url_for("index"))

    return redirect(url_for("report_view", check_id=result["check_id"]))


@app.route("/report/<check_id>", methods=["GET"])
def report_view(check_id):
    record = get_check_record(check_id)
    if not record:
        abort(404)
    return render_template("report.html", record=record)


@app.route("/download/<check_id>", methods=["GET"])
def download_report(check_id):
    record = get_check_record(check_id)
    if not record:
        abort(404)

    report_path = REPORTS_DIR / record["report_filename"]
    if not report_path.exists():
        flash("Файл отчёта не найден на диске.", "error")
        return redirect(url_for("history_view"))

    return send_file(
        report_path,
        as_attachment=True,
        download_name=record["report_filename"],
        mimetype="application/pdf",
    )


@app.route("/settings", methods=["GET", "POST"])
def settings_view():
    if request.method == "POST":
        action = request.form.get("action", "save")
        selected_profile_id = request.form.get("profile_id", "sto_006_2025")

        if action == "reset":
            reset_settings(selected_profile_id)
            flash("Параметры сброшены к значениям выбранного стандарта.", "success")
            return redirect(url_for("settings_view"))

        if action == "switch_preset":
            reset_settings(selected_profile_id)
            flash("Загружен профиль стандарта.", "success")
            return redirect(url_for("settings_view"))

        updated = {
            "profile_id": selected_profile_id,
            "allowed_body_fonts": request.form.get("allowed_body_fonts", "timesnewroman"),
            "allowed_heading_fonts": request.form.get("allowed_heading_fonts", "timesnewroman"),
            "allowed_table_fonts": request.form.get("allowed_table_fonts", "timesnewroman"),
            "allowed_reference_fonts": request.form.get(
                "allowed_reference_fonts", "timesnewroman"
            ),
            "body_font_size": float(request.form.get("body_font_size", 14.0)),
            "min_font_size": float(request.form.get("min_font_size", 13.8)),
            "max_font_size": float(request.form.get("max_font_size", 14.4)),
            "heading_font_size": float(request.form.get("heading_font_size", 14.0)),
            "table_title_font_size": float(request.form.get("table_title_font_size", 14.0)),
            "font_size_tolerance": float(request.form.get("font_size_tolerance", 0.2)),
            "left_margin_pt": float(request.form.get("left_margin_pt", 85.0)),
            "right_margin_pt": float(request.form.get("right_margin_pt", 553.0)),
            "alignment_tolerance": float(request.form.get("alignment_tolerance", 12.0)),
            "required_indent": float(request.form.get("required_indent", 35.4)),
            "indent_tolerance": float(request.form.get("indent_tolerance", 10.0)),
            "no_indent_tolerance": float(request.form.get("no_indent_tolerance", 5.0)),
            "line_spacing_ratio": float(request.form.get("line_spacing_ratio", 1.5)),
            "line_spacing_tolerance": float(request.form.get("line_spacing_tolerance", 0.2)),
            "require_bold_headings": "require_bold_headings" in request.form,
            "prohibit_trailing_dots": "prohibit_trailing_dots" in request.form,
            "prohibit_table_number_sign": "prohibit_table_number_sign" in request.form,
        }
        save_settings(updated)
        flash("Параметры проверки успешно сохранены и применены.", "success")
        return redirect(url_for("settings_view"))

    current = load_current_settings()
    return render_template(
        "settings.html",
        settings=current,
        profiles=AVAILABLE_PROFILES,
    )


@app.route("/history", methods=["GET"])
def history_view():
    records = get_all_history()
    return render_template("history.html", records=records)


@app.route("/history/delete/<check_id>", methods=["POST"])
def history_delete(check_id):
    delete_history_item(check_id)
    flash("Запись удалена из истории.", "success")
    return redirect(url_for("history_view"))


@app.route("/history/clear", methods=["POST"])
def history_clear():
    clear_all_history()
    flash("Локальная история проверок полностью очищена.", "success")
    return redirect(url_for("history_view"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)