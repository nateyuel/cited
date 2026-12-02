import hashlib
from pathlib import Path

import pytest
from pydantic import ValidationError

from cited.eval.testset import LibraryDocument, Question, TestSet, check_testset
from cited.text import normalize
from tests.pdfs import make_pdf


def test_normalize_ignores_case_whitespace_and_curly_quotes() -> None:
    assert normalize("An  event\N{RIGHT SINGLE QUOTATION MARK}s\nRISK") == "an event's risk"


def test_an_answerable_question_needs_its_evidence() -> None:
    with pytest.raises(ValidationError):
        Question(id="q", question="?", answerable=True, expected_doc="a.pdf", expected_pages=[1])


def test_an_unanswerable_question_needs_absent_terms() -> None:
    with pytest.raises(ValidationError):
        Question(id="q", question="?", answerable=False)


def library(tmp_path: Path) -> tuple[Path, LibraryDocument]:
    data = make_pdf([["Page one is about apples."], ["Page two is about pears."]])
    (tmp_path / "fruit.pdf").write_bytes(data)
    doc = LibraryDocument(
        file="fruit.pdf", title="Fruit", url="", sha256=hashlib.sha256(data).hexdigest()
    )
    return tmp_path, doc


def answerable(evidence: str, pages: list[int]) -> Question:
    return Question(
        id="q1",
        question="?",
        answerable=True,
        expected_doc="fruit.pdf",
        expected_pages=pages,
        evidence=evidence,
    )


def test_check_accepts_evidence_found_on_the_expected_page(tmp_path: Path) -> None:
    path, doc = library(tmp_path)

    testset = TestSet(documents=[doc], questions=[answerable("about pears", [2])])

    assert check_testset(testset, path) == []


def test_check_reports_evidence_on_the_wrong_page(tmp_path: Path) -> None:
    path, doc = library(tmp_path)

    testset = TestSet(documents=[doc], questions=[answerable("about pears", [1])])

    assert check_testset(testset, path) == ["q1: evidence not found on page(s) [1]"]


def test_check_reports_an_absent_term_that_appears(tmp_path: Path) -> None:
    path, doc = library(tmp_path)
    question = Question(id="u1", question="?", answerable=False, absent=["apples", "mango"])

    problems = check_testset(TestSet(documents=[doc], questions=[question]), path)

    assert problems == ["u1: term 'apples' appears in ['fruit.pdf']"]


def test_check_reports_a_missing_or_changed_library_file(tmp_path: Path) -> None:
    path, doc = library(tmp_path)
    (path / "fruit.pdf").write_bytes(b"changed")

    problems = check_testset(TestSet(documents=[doc], questions=[]), path)

    assert problems == ["fruit.pdf: checksum differs from the test set"]
