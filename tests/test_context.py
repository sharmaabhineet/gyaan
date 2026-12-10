import pytest

from gyaan.context import assemble_context
from gyaan.documents import Document


def test_assemble_context_includes_content_and_source_attribution() -> None:
    doc = Document(
        identifier="docs/philosophy.md",
        source_path="docs/philosophy.md",
        content="Gyaan builds AI-native systems from first principles.",
    )

    context = assemble_context([doc])

    assert context == (
        "Source: docs/philosophy.md\n\n"
        "Gyaan builds AI-native systems from first principles."
    )


def test_assemble_context_preserves_deterministic_ordering() -> None:
    first = Document(
        identifier="docs/philosophy.md",
        source_path="docs/philosophy.md",
        content="Build from first principles.",
    )
    second = Document(
        identifier="docs/adr/0001-first-principles.md",
        source_path="docs/adr/0001-first-principles.md",
        content="Avoid AI orchestration frameworks.",
    )

    context = assemble_context([first, second])

    assert context == (
        "Source: docs/philosophy.md\n\n"
        "Build from first principles.\n\n"
        "Source: docs/adr/0001-first-principles.md\n\n"
        "Avoid AI orchestration frameworks."
    )


def test_assemble_context_returns_none_for_empty_results() -> None:
    assert assemble_context([]) is None


def test_assemble_context_returns_none_when_documents_have_blank_content() -> None:
    blank_doc = Document(
        identifier="docs/empty.md",
        source_path="docs/empty.md",
        content="   \n  ",
    )

    assert assemble_context([blank_doc]) is None


def test_assemble_context_removes_duplicate_entries() -> None:
    doc = Document(
        identifier="docs/philosophy.md",
        source_path="docs/philosophy.md",
        content="Build from first principles.",
    )
    same_content_different_id = Document(
        identifier="docs/philosophy-copy.md",
        source_path="docs/philosophy.md",
        content="Build from first principles.",
    )

    context = assemble_context([doc, doc, same_content_different_id])

    assert context == "Source: docs/philosophy.md\n\nBuild from first principles."


def test_assemble_context_bounds_output_length_for_oversized_first_document() -> None:
    first = Document(
        identifier="docs/first.md",
        source_path="docs/first.md",
        content="A" * 80,
    )
    second = Document(
        identifier="docs/second.md",
        source_path="docs/second.md",
        content="B" * 80,
    )

    context = assemble_context([first, second], max_chars=60)

    assert context is not None
    assert len(context) <= 60
    assert context.startswith("Source: docs/first.md\n\n")
    assert "docs/second.md" not in context


def test_assemble_context_omits_subsequent_document_that_exceeds_budget() -> None:
    first = Document(
        identifier="docs/first.md",
        source_path="docs/first.md",
        content="Complete first document.",
    )
    second = Document(
        identifier="docs/second.md",
        source_path="docs/second.md",
        content="Second document that is too long to fit completely in budget.",
    )

    context = assemble_context([first, second], max_chars=60)

    assert context == "Source: docs/first.md\n\nComplete first document."


def test_assemble_context_returns_none_when_budget_cannot_fit_header() -> None:
    doc = Document(
        identifier="docs/philosophy.md",
        source_path="docs/philosophy.md",
        content="Build from first principles.",
    )

    assert assemble_context([doc], max_chars=10) is None


def test_assemble_context_rejects_non_positive_max_chars() -> None:
    with pytest.raises(ValueError, match="max_chars must be at least 1"):
        assemble_context([], max_chars=0)
