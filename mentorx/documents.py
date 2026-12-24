"""Read study material and pick the parts that matter for a question."""
import re
from collections import Counter
from pathlib import Path

import docx
from pptx import Presentation
from pypdf import PdfReader

SUPPORTED = {".pdf", ".docx", ".pptx", ".txt", ".md", ".csv"}
STOPWORDS = frozenset(
    "a an the and or but if because as what when where how which who is are was were be been being have has had do "
    "does did to at in on by for with about against between into through of from that this these those it its they "
    "their them we you your not can will would should may also than then there here such each more most other some "
    "في من الى إلى على عن ان أن إن هو هي هذا هذه ذلك التي الذي ما لا لم كل او أو ثم بين مع كان كانت".split()
)


class UnreadableDocument(ValueError):
    """The file cannot be used; the message is shown to the student."""


def read(path: str) -> str:
    suffix = Path(path).suffix.lower()
    try:
        if suffix == ".pdf":
            text = "\n\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
        elif suffix == ".docx":
            document = docx.Document(path)
            cells = [cell.text for table in document.tables for row in table.rows for cell in row.cells]
            text = "\n\n".join([p.text for p in document.paragraphs] + cells)
        elif suffix == ".pptx":
            slides = Presentation(path).slides
            text = "\n\n".join(
                "\n".join(shape.text_frame.text for shape in slide.shapes if shape.has_text_frame) for slide in slides
            )
        elif suffix in SUPPORTED:
            text = Path(path).read_text(encoding="utf-8-sig")
        else:
            raise UnreadableDocument(f"Unsupported file type '{suffix}'. Use PDF, DOCX, PPTX, TXT, MD or CSV.")
    except UnreadableDocument:
        raise
    except Exception as error:
        raise UnreadableDocument("The file could not be read. It may be damaged or password-protected.") from error
    if not text.strip():
        raise UnreadableDocument("No text found in this file. Scanned pages are not supported.")
    return text.strip()


def words(text: str) -> list[str]:
    return [w for w in re.findall(r"[^\W\d_]{2,}", text.lower()) if w not in STOPWORDS]


def key_terms(text: str, count: int = 15) -> list[str]:
    return [term for term, _ in Counter(w for w in words(text) if len(w) > 3).most_common(count)]


def relevant(text: str, query: str, limit: int = 6000) -> str:
    """Return the passages that share the most words with the query, in document order, up to `limit` characters."""
    if len(text) <= limit:
        return text
    passages = [p for block in re.split(r"\n\s*\n", text) for p in _pieces(block.strip(), 1000) if p]
    wanted = set(words(query))
    scores = [len(wanted & set(words(p))) for p in passages]
    chosen, size = set(), 0
    for i in sorted(range(len(passages)), key=lambda i: (-scores[i], i)):
        if size + len(passages[i]) > limit:
            break
        chosen.add(i)
        size += len(passages[i])
    return "\n\n".join(passages[i] for i in sorted(chosen))


def _pieces(block: str, size: int) -> list[str]:
    return [block[i : i + size] for i in range(0, len(block), size)]
