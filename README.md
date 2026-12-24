# MentorX

A study assistant that runs on your own computer. Upload your notes, then ask questions about them, get a concept explained at your level, or take a quiz. The language model is Gemma 3 (4B) through Ollama, so nothing you upload leaves your machine.

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Aalezz/MentorX/blob/main/colab.ipynb) Try it on a free Google GPU without installing anything.

MentorX was the capstone project of a team of five AI engineering students at Bahçeşehir University (December 2024 to June 2025), led by Alezz Aldumaini.

## What it does

- **Reads** PDF, DOCX, PPTX, TXT, MD and CSV files.
- **Answers questions** from the parts of the material that match the question.
- **Explains concepts** at beginner, intermediate or advanced level.
- **Writes quizzes** of 1 to 10 multiple-choice questions, with instant feedback. Questions that come back incomplete, or whose answer is not one of the options, are dropped.

If Ollama is not running, the app says so. It never shows made-up answers.

## Run it

You need Python 3.10 or later and [Ollama](https://ollama.com/download).

```bash
git clone https://github.com/Aalezz/MentorX.git
cd MentorX
pip install -r requirements.txt
ollama pull gemma3:4b
python app.py
```

Open http://localhost:5000. Set `OLLAMA_MODEL` to use another model, or `OLLAMA_URL` if Ollama runs elsewhere. The model is a 3.3 GB download and also runs without a graphics card, slowly.

**Why Gemma 3.** The capstone used Mistral 7B. Asked the same Arabic question about the same notes, Mistral invented the terms and Gemma answered correctly. That is a small check, not a benchmark.

## Tests

```bash
pip install pytest && pytest
```

The tests use a stand-in for Ollama, so they need no model.

## How it is built

| Part | What it does |
|---|---|
| `app.py` | Flask routes |
| `mentorx/documents.py` | Reads files and picks the passages that share the most words with a question |
| `mentorx/tutor.py` | Prompts and calls to Ollama; quizzes use a JSON schema |
| `templates/`, `static/` | The web page |

## Limits

- Scanned pages are not supported.
- Passages are matched by shared words, not by meaning.
- Quizzes use the first 6,000 characters of the material.
- Answers have not been scored for accuracy. Check anything important against your notes.

## About this version

The repository used to hold a zip of an unfinished build whose page and server did not work together, with sample dashboards for students, teachers and parents. This version keeps the parts that work with a real model. The sample dashboards and login are gone.
