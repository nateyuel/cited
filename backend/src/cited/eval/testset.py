"""The evaluation test set: a document library and questions with expected pages."""

import hashlib
import re
from pathlib import Path

from pydantic import BaseModel, model_validator

from cited.ingest.parse import parse_pdf
from cited.text import normalize


class LibraryDocument(BaseModel):
    file: str
    title: str
    url: str
    sha256: str


class Question(BaseModel):
    id: str
    question: str
    answerable: bool
    # Answerable questions name the document and the PDF pages (1-based) that hold the
    # answer, plus a short quote from those pages that proves it.
    expected_doc: str | None = None
    expected_pages: list[int] = []
    evidence: str | None = None
    # Unanswerable questions list terms that must not appear anywhere in the library.
    absent: list[str] = []

    @model_validator(mode="after")
    def _has_the_fields_its_kind_needs(self) -> "Question":
        if self.answerable and not (self.expected_doc and self.expected_pages and self.evidence):
            raise ValueError(f"{self.id}: needs expected_doc, expected_pages and evidence")
        if not self.answerable and not self.absent:
            raise ValueError(f"{self.id}: needs at least one absent term")
        return self


class TestSet(BaseModel):
    __test__ = False  # not a pytest class

    documents: list[LibraryDocument]
    questions: list[Question]


def load_testset(path: Path) -> TestSet:
    return TestSet.model_validate_json(path.read_text())


def page_texts(pdf: bytes) -> dict[int, str]:
    """Normalized text of each page, in the same form the chunker sees it."""
    _, blocks = parse_pdf(pdf)
    pages: dict[int, list[str]] = {}
    for block in blocks:
        pages.setdefault(block.page, []).append(block.text)
    return {page: normalize(" ".join(parts)) for page, parts in pages.items()}


def check_testset(testset: TestSet, library: Path) -> list[str]:
    """Return problems found by checking the questions against the PDFs."""
    problems: list[str] = []
    texts: dict[str, dict[int, str]] = {}
    for doc in testset.documents:
        path = library / doc.file
        if not path.exists():
            problems.append(f"{doc.file}: missing (run `cited eval fetch`)")
            continue
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != doc.sha256:
            problems.append(f"{doc.file}: checksum differs from the test set")
            continue
        texts[doc.file] = page_texts(data)

    for q in testset.questions:
        if q.answerable:
            assert q.expected_doc and q.evidence
            pages = texts.get(q.expected_doc)
            if pages is None:
                problems.append(f"{q.id}: document {q.expected_doc} is not in the library")
                continue
            quote = normalize(q.evidence)
            missing = [p for p in q.expected_pages if quote not in pages.get(p, "")]
            if missing:
                problems.append(f"{q.id}: evidence not found on page(s) {missing}")
        else:
            for term in q.absent:
                pattern = re.compile(rf"\b{re.escape(normalize(term))}\b")
                found = [
                    f
                    for f, pages in texts.items()
                    if any(pattern.search(t) for t in pages.values())
                ]
                if found:
                    problems.append(f"{q.id}: term {term!r} appears in {found}")
    return problems
