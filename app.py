"""MentorX web app. Start Ollama, then run `python app.py`."""
import os
import tempfile
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from mentorx.documents import SUPPORTED, UnreadableDocument, key_terms, read
from mentorx.tutor import DIFFICULTIES, LEVELS, ModelUnavailable, Tutor

MAX_TEXT = 500_000


def create_app(tutor: Tutor | None = None) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
    tutor = tutor or Tutor()

    def field(name: str, required: bool = True) -> str:
        value = str((request.get_json(silent=True) or {}).get(name) or "").strip()
        if required and not value:
            raise ValueError(f"'{name}' is missing.")
        return value[:MAX_TEXT]

    @app.errorhandler(ValueError)
    def bad_request(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(413)
    def too_large(_):
        return jsonify(error="The file is larger than 20 MB."), 413

    @app.errorhandler(ModelUnavailable)
    def model_unavailable(error):
        return jsonify(error=str(error)), 503

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.post("/api/upload")
    def upload():
        file = request.files.get("file")
        if not file or not file.filename:
            raise ValueError("Choose a file first.")
        suffix = Path(file.filename).suffix.lower()
        if suffix not in SUPPORTED:
            raise UnreadableDocument(f"Unsupported file type '{suffix}'. Use PDF, DOCX, PPTX, TXT, MD or CSV.")
        # The student's file is read from a temporary copy and not kept.
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "upload" + suffix)
            file.save(path)
            text = read(path)[:MAX_TEXT]
        return jsonify(content=text, key_terms=key_terms(text))

    @app.post("/api/ask-question")
    def ask():
        return jsonify(answer=tutor.ask(field("question"), field("context")))

    @app.post("/api/explain-concept")
    def explain():
        level = field("level", required=False) or "beginner"
        if level not in LEVELS:
            raise ValueError("Unknown level.")
        return jsonify(answer=tutor.explain(field("concept"), field("context", required=False), level))

    @app.post("/api/generate-questions")
    def questions():
        difficulty = field("difficulty", required=False) or "medium"
        if difficulty not in DIFFICULTIES:
            raise ValueError("Unknown difficulty.")
        count = min(max(int(field("num_questions", required=False) or 5), 1), 10)
        return jsonify(questions=tutor.quiz(field("content"), count, difficulty))

    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000)
