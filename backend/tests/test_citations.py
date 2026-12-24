import pytest

from cited.answer.citations import Passage, VerifiedAnswer, verify_answer

RISK = "Risk is the composite measure of an event's probability of occurring and its consequences."
SAFE = "Safe systems should not endanger human life, health, property, or the environment."


def passage(ref: int, text: str, page: int = 1) -> Passage:
    return Passage(ref, ref * 10, 1, "doc.pdf", page, text, [(0.0, 0.0, 1.0, 1.0)])


PASSAGES = [passage(1, RISK, page=9), passage(2, SAFE, page=19)]


def verify(raw: str) -> VerifiedAnswer:
    return verify_answer(raw, PASSAGES)


def test_a_quote_found_in_its_passage_supports_the_sentence() -> None:
    answer = verify('Risk combines probability and impact. [c1: "composite measure of an event"]')

    [statement] = answer.statements
    assert statement.supported
    assert statement.text == "Risk combines probability and impact."
    assert statement.citations[0].passage.page == 9
    assert answer.rejected_citations == 0


def test_a_citation_before_the_full_stop_is_attached_to_its_sentence() -> None:
    answer = verify('Risk combines probability and impact [c1: "composite measure of an event"].')

    [statement] = answer.statements
    assert statement.supported
    assert statement.text == "Risk combines probability and impact."


def test_each_sentence_keeps_only_its_own_citations() -> None:
    answer = verify(
        'Risk is a composite. [c1: "composite measure of an event"] '
        'Safety protects people. [c2: "endanger human life, health, property"]'
    )

    assert [s.text for s in answer.statements] == [
        "Risk is a composite.",
        "Safety protects people.",
    ]
    assert [c.passage.ref for s in answer.statements for c in s.citations] == [1, 2]


def test_a_sentence_can_cite_two_passages() -> None:
    answer = verify(
        'Both matter. [c1: "composite measure of an event"] [c2: "endanger human life, health"]'
    )

    [statement] = answer.statements
    assert [c.passage.ref for c in statement.citations] == [1, 2]


def test_a_fabricated_quote_is_dropped_and_the_sentence_is_unsupported() -> None:
    answer = verify('Risk is always zero. [c1: "risk is always exactly zero in practice"]')

    [statement] = answer.statements
    assert not statement.supported
    assert statement.citations == []
    assert answer.rejected_citations == 1


def test_a_real_quote_cited_against_the_wrong_passage_is_rejected() -> None:
    answer = verify('Risk is a composite. [c2: "composite measure of an event"]')

    assert not answer.statements[0].supported
    assert answer.rejected_citations == 1


def test_a_citation_of_an_unknown_passage_is_rejected() -> None:
    answer = verify('Something. [c9: "composite measure of an event"]')

    assert not answer.statements[0].supported
    assert answer.rejected_citations == 1


def test_a_quote_shorter_than_four_words_does_not_count() -> None:
    answer = verify('Risk matters. [c1: "composite measure"]')

    assert not answer.statements[0].supported


def test_the_match_ignores_case_whitespace_and_curly_quotes() -> None:
    quote = (
        "\N{LEFT DOUBLE QUOTATION MARK}COMPOSITE   measure of an\n"
        "event\N{RIGHT SINGLE QUOTATION MARK}s probability\N{RIGHT DOUBLE QUOTATION MARK}"
    )
    answer = verify(f"Risk matters. [c1: {quote}]")

    assert answer.statements[0].supported


def test_a_sentence_without_any_citation_is_unsupported() -> None:
    answer = verify("This sentence cites nothing.")

    [statement] = answer.statements
    assert not statement.supported
    assert answer.rejected_citations == 0


def test_a_bare_reference_without_a_quote_is_removed_and_not_trusted() -> None:
    answer = verify("Risk matters [c1].")

    [statement] = answer.statements
    assert statement.text == "Risk matters ."
    assert not statement.supported


def test_one_bad_citation_does_not_cancel_a_good_one() -> None:
    answer = verify(
        'Risk matters. [c1: "composite measure of an event"] [c1: "a quote that is not there"]'
    )

    [statement] = answer.statements
    assert statement.supported
    assert len(statement.citations) == 1
    assert answer.rejected_citations == 1


def test_a_repeated_citation_is_listed_once() -> None:
    answer = verify(
        'Risk matters. [c1: "composite measure of an event"] [c1: "composite measure of an event"]'
    )

    assert len(answer.statements[0].citations) == 1


@pytest.mark.parametrize("raw", ["", "   ", "\n"])
def test_an_empty_answer_has_no_statements(raw: str) -> None:
    assert verify(raw).statements == []


def test_a_typographic_hyphen_matches_the_plain_one_in_the_passage() -> None:
    passages = [passage(1, "Systems should be privacy-enhanced and accountable.")]
    raw = 'They protect privacy [c1: "Systems should be privacy\N{NON-BREAKING HYPHEN}enhanced"].'

    answer = verify_answer(raw, passages)

    assert answer.statements[0].supported
    assert answer.rejected_citations == 0


@pytest.mark.parametrize(
    "marker",
    [
        '【c1: "composite measure of an event"】',
        '【c1: "composite measure of an event"}',
        '[c1: "composite measure of an event"}',
    ],
)
def test_the_brackets_gpt_oss_writes_are_read_too(marker: str) -> None:
    answer = verify(f"Risk combines probability and impact. {marker}")

    [statement] = answer.statements
    assert statement.supported
    assert statement.text == "Risk combines probability and impact."


def test_other_brackets_do_not_loosen_the_check() -> None:
    answer = verify('Risk is invented here. 【c1: "an invented quote of words"】')

    [statement] = answer.statements
    assert not statement.supported
    assert answer.rejected_citations == 1


def test_a_bare_reference_in_native_brackets_is_removed() -> None:
    [statement] = verify("Risk matters 【c1】.").statements

    assert statement.text == "Risk matters ."
    assert not statement.supported


def test_a_quote_shortened_with_an_ellipsis_is_not_word_for_word() -> None:
    answer = verify('Risk combines both. [c1: "composite measure … probability of occurring"]')

    assert not answer.statements[0].supported
    assert answer.rejected_citations == 1
