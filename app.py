"""Flask entry point for the HTML ID Generator web app.

Run locally with::

    python app.py

The heavy lifting lives in :mod:`id_engine` so it can be tested in isolation.
"""

from __future__ import annotations

import os
import tempfile

from flask import Flask, jsonify, render_template, request
from werkzeug.exceptions import RequestEntityTooLarge
from werkzeug.utils import secure_filename

from id_engine import analyze_html, apply_ids

UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "uploads")
MAX_UPLOAD_BYTES = 16 * 1024 * 1024  # 16 MB

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES
app.config["JSON_SORT_KEYS"] = False

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


@app.errorhandler(RequestEntityTooLarge)
def handle_too_large(_error):
    limit_mb = MAX_UPLOAD_BYTES // (1024 * 1024)
    return jsonify({"error": f"File is too large. Maximum size is {limit_mb} MB."}), 413


def _read_uploaded_file(file_storage) -> str:
    """Read an uploaded file safely, never trusting the client filename."""
    filename = secure_filename(file_storage.filename or "")
    suffix = os.path.splitext(filename)[1] or ".html"

    descriptor, path = tempfile.mkstemp(suffix=suffix, dir=app.config["UPLOAD_FOLDER"])
    os.close(descriptor)
    try:
        file_storage.save(path)
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read()
    finally:
        try:
            os.remove(path)
        except OSError:  # pragma: no cover - best effort cleanup
            pass


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/analyze", methods=["POST"])
def analyze():
    if "file" in request.files and request.files["file"].filename:
        html_content = _read_uploaded_file(request.files["file"])
    else:
        html_content = request.form.get("html_content", "")

    if not html_content or not html_content.strip():
        return jsonify({"error": "No HTML content was provided."}), 400

    suggestions = analyze_html(html_content)
    return jsonify(
        {
            "suggestions": suggestions,
            "original_html": html_content,
            "count": len(suggestions),
        }
    )


@app.route("/apply", methods=["POST"])
def apply():
    data = request.get_json(silent=True) or {}
    html_content = data.get("html_content", "")
    id_mapping = data.get("id_mapping", {})

    if not isinstance(html_content, str) or not html_content.strip():
        return jsonify({"error": "No HTML content was provided."}), 400
    if not isinstance(id_mapping, dict):
        return jsonify({"error": "id_mapping must be an object."}), 400

    updated_html = apply_ids(html_content, id_mapping)
    return jsonify({"updated_html": updated_html, "applied": len(id_mapping)})


if __name__ == "__main__":
    app.run(
        host=os.environ.get("IDGEN_HOST", "127.0.0.1"),
        port=int(os.environ.get("IDGEN_PORT", "5000")),
        debug=os.environ.get("IDGEN_DEBUG", "1") == "1",
    )
