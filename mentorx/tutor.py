"""Answer, explain and write quizzes with a language model running locally in Ollama."""
import json
import os
import re

import requests

from mentorx.documents import relevant

LEVELS = {
    "beginner": "Use everyday language and a simple example. Avoid technical terms, or define them.",
    "intermediate": "Use clear language with the main technical terms.",
    "advanced": "Give full technical depth.",
}
DIFFICULTIES = ("easy", "medium", "hard")
QUIZ_SCHEMA = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question": {"type": "string"},
                    "options": {"type": "array", "items": {"type": "string"}, "minItems": 4, "maxItems": 4},
                    # The model writes the reason before the answer, and the answer as text: it miscounts positions.
                    "explanation": {"type": "string"},
                    "answer": {"type": "string"},
                },
                "required": ["question", "options", "explanation", "answer"],
            },
        }
    },
    "required": ["questions"],
}


def in_arabic(text: str) -> str:
    """Ask for Arabic at the end of the prompt if `text` is Arabic. Small models otherwise often answer in English."""
    arabic, latin = len(re.findall(r"[\u0621-\u064A]", text)), len(re.findall(r"[A-Za-z]", text))
    return "\n\nWrite in Arabic. اكتب بالعربية." if arabic > latin else ""


class ModelUnavailable(RuntimeError):
    """Ollama did not give a usable answer; the message is shown to the student."""


class Tutor:
    wait = 600  # seconds; a computer without a graphics card can need minutes

    def __init__(self, url: str | None = None, model: str | None = None):
        self.url = url or os.getenv("OLLAMA_URL", "http://localhost:11434")
        self.model = model or os.getenv("OLLAMA_MODEL", "gemma3:4b")

    def ask(self, question: str, material: str) -> str:
        return self._chat(
            "Answer the student's question using only the study material. If the material does not contain the "
            "answer, say so. Answer in the language of the question.",
            f"Study material:\n{relevant(material, question)}\n\nQuestion: {question}{in_arabic(question)}",
        )

    def explain(self, concept: str, material: str, level: str) -> str:
        prompt = f"Concept: {concept}"
        if material:
            prompt = f"Study material:\n{relevant(material, concept)}\n\n{prompt}"
        return self._chat(
            f"Explain the concept to a student. {LEVELS[level]} Use the study material if there is any. "
            "Use at most 200 words.",
            f"{prompt}{in_arabic(concept)}",
        )

    def quiz(self, material: str, count: int, difficulty: str) -> list[dict]:
        reply = self._chat(
            f"Write exactly {count} {difficulty} multiple-choice questions about the study material, in its language. "
            "Each has four options. Exactly one is correct and the other three are clearly wrong. Then give a short "
            "explanation of why it is correct, and `answer`: the correct option, copied word for word.",
            f"Study material:\n{material[:6000]}{in_arabic(material[:6000])}",
            QUIZ_SCHEMA,
        )
        try:
            questions = json.loads(reply)["questions"]
        except (json.JSONDecodeError, KeyError, TypeError) as error:
            raise ModelUnavailable("The model did not return a valid quiz. Try again.") from error
        valid = [q for q in map(self._check, questions) if q][:count]
        if not valid:
            raise ModelUnavailable("The model did not return a valid quiz. Try again.")
        return valid

    @staticmethod
    def _check(item: dict) -> dict | None:
        """Return the question with the position of its correct option, or None if it cannot be used."""
        # Some models number the options themselves, as in "B) Light", or leave a quotation mark at the end.
        options, [answer] = (
            [re.sub(r"^[A-Da-d1-4][).:]\s+", "", str(text).strip(' \n"“”')) for text in texts]
            for texts in (item.get("options") or [], [item.get("answer") or ""])
        )
        if not item.get("question") or len(set(options)) != 4 or answer not in options:
            return None
        return {"question": item["question"], "options": options, "correct": options.index(answer),
                "explanation": item.get("explanation", "")}

    def _chat(self, system: str, prompt: str, schema: dict | None = None) -> str:
        body = {
            "model": self.model,
            "stream": False,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
            "options": {"temperature": 0.3, "num_ctx": 8192},
        }
        if schema:
            body["format"] = schema
        try:
            response = requests.post(f"{self.url}/api/chat", json=body, timeout=(5, self.wait))
        except requests.ReadTimeout as error:
            raise ModelUnavailable("The model took too long to answer. Try fewer questions or a smaller model.") from error
        except requests.RequestException as error:
            raise ModelUnavailable("Ollama is not running. Start it with: ollama serve") from error
        if response.status_code == 404:
            raise ModelUnavailable(f"The model is not installed. Run: ollama pull {self.model}")
        if not response.ok:
            raise ModelUnavailable("Ollama could not answer. Check its log.")
        return response.json()["message"]["content"].strip()
