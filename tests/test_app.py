"""Run the app against a local server that answers like Ollama."""
import io
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import docx
import pytest
from pptx import Presentation

from app import create_app
from mentorx.documents import key_terms, relevant
from mentorx.tutor import Tutor

FROM_MODEL = {"question": "What do plants absorb?", "options": ["Sound", "Light", "Sand", "Oil"],
              "explanation": "Photosynthesis uses light.", "answer": "Light"}
SHOWN = {"question": "What do plants absorb?", "options": ["Sound", "Light", "Sand", "Oil"], "correct": 1,
         "explanation": "Photosynthesis uses light."}


@pytest.fixture
def ollama():
    class Handler(BaseHTTPRequestHandler):
        requests, reply, status, delay = [], "an answer", 200, 0

        def do_POST(self):
            Handler.requests.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            time.sleep(Handler.delay)
            self.send_response(Handler.status)
            self.end_headers()
            self.wfile.write(json.dumps({"message": {"content": Handler.reply}}).encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Handler.url = f"http://127.0.0.1:{server.server_port}"
    yield Handler
    server.shutdown()


@pytest.fixture
def client(ollama):
    return create_app(Tutor(ollama.url)).test_client()


def upload(client, name, data):
    return client.post("/api/upload", data={"file": (io.BytesIO(data), name)})


def test_question_is_answered_from_the_material(client, ollama):
    body = client.post("/api/ask-question", json={"question": "What is a cell?", "context": "Cells are units."}).json
    assert body == {"answer": "an answer"}
    assert "Cells are units." in ollama.requests[0]["messages"][1]["content"]
    assert ollama.requests[0]["model"] == "gemma3:4b"


def test_arabic_is_asked_for_only_when_the_question_is_arabic(client, ollama):
    for question in ("ما هي الخلية؟", "What is a cell?"):
        client.post("/api/ask-question", json={"question": question, "context": "Cells are units."})
    arabic, english = (r["messages"][1]["content"] for r in ollama.requests)
    assert arabic.endswith("Write in Arabic. اكتب بالعربية.") and english.endswith("What is a cell?")


def test_explanation_level_changes_the_instructions(client, ollama):
    for level in ("beginner", "advanced"):
        client.post("/api/explain-concept", json={"concept": "osmosis", "level": level})
    first, second = (r["messages"][0]["content"] for r in ollama.requests)
    assert "everyday language" in first and "technical depth" in second


def test_quiz_drops_malformed_questions(client, ollama):
    numbered = {**FROM_MODEL, "options": ["A) Sound", "B) Light", "C) Sand", "D) Oil”"], "answer": "B) Light"}
    bad = [{**FROM_MODEL, "answer": "Water"}, {**FROM_MODEL, "options": ["Light"]}]
    ollama.reply = json.dumps({"questions": [FROM_MODEL, *bad, numbered]})
    body = client.post("/api/generate-questions", json={"content": "Plants", "num_questions": 5}).json
    assert body["questions"] == [SHOWN, SHOWN]
    assert ollama.requests[0]["format"]["required"] == ["questions"]


def test_unusable_quiz_is_an_error(client, ollama):
    ollama.reply = "Sorry, no JSON"
    assert client.post("/api/generate-questions", json={"content": "Plants"}).status_code == 503


def test_missing_ollama_is_reported_and_nothing_is_invented():
    client = create_app(Tutor("http://127.0.0.1:9")).test_client()
    response = client.post("/api/ask-question", json={"question": "Why?", "context": "Because."})
    assert response.status_code == 503 and "ollama serve" in response.json["error"]


def test_slow_model_is_not_reported_as_missing(ollama, monkeypatch):
    monkeypatch.setattr(Tutor, "wait", 0.05)
    ollama.delay = 0.5
    response = create_app(Tutor(ollama.url)).test_client().post(
        "/api/ask-question", json={"question": "What is a cell?", "context": "Cells are units."})
    assert response.status_code == 503 and "too long" in response.json["error"]


def test_missing_model_tells_how_to_install_it(client, ollama):
    ollama.status = 404
    response = client.post("/api/ask-question", json={"question": "Why?", "context": "Because."})
    assert "ollama pull gemma3:4b" in response.json["error"]


def test_docx_and_pptx_are_read(client):
    document, buffer = docx.Document(), io.BytesIO()
    document.add_paragraph("Mitochondria produce energy")
    document.save(buffer)
    assert "Mitochondria" in upload(client, "a.docx", buffer.getvalue()).json["content"]

    slides, buffer = Presentation(), io.BytesIO()
    slides.slides.add_slide(slides.slide_layouts[0]).shapes.title.text = "Newton's laws"
    slides.save(buffer)
    assert "Newton" in upload(client, "a.pptx", buffer.getvalue()).json["content"]


def test_bad_uploads_are_rejected(client):
    assert upload(client, "../../evil.exe", b"x").status_code == 400
    assert upload(client, "empty.txt", b"  ").status_code == 400
    assert upload(client, "broken.pdf", b"not a pdf").status_code == 400


def test_long_material_is_cut_to_the_relevant_part():
    text = "\n\n".join(["Filler about nothing in particular. " * 20] * 30 + ["The capital of Atlantis is Poseidonis."])
    assert "Poseidonis" in relevant(text, "What is the capital of Atlantis?")
    assert len(relevant(text, "capital")) < 7000


def test_key_terms_skip_common_words():
    assert key_terms("The enzyme and the enzyme with the protein")[0] == "enzyme"
