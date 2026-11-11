from pathlib import Path

import pytest

from gyaan.documents import Document, load_documents
from gyaan.retrieval import DocumentRetriever, tokenize


def test_tokenize_normalizes_case_and_removes_stop_words() -> None:
    tokens = tokenize("Why does Gyaan avoid AI-Native agent frameworks?")

    assert tokens == ["gyaan", "avoid", "ai", "native", "agent", "frameworks"]


def test_retrieve_returns_matching_document() -> None:
    docs = [
        Document(
            identifier="docs/philosophy.md",
            source_path="docs/philosophy.md",
            content="Gyaan builds AI-native systems from first principles.",
        ),
        Document(
            identifier="docs/glossary.md",
            source_path="docs/glossary.md",
            content="An embedding captures semantic meaning as a vector.",
        ),
    ]
    retriever = DocumentRetriever(docs)

    results = retriever.retrieve("first principles")

    assert results == [docs[0]]


def test_retrieve_returns_empty_list_when_no_terms_match() -> None:
    docs = [
        Document(
            identifier="docs/philosophy.md",
            source_path="docs/philosophy.md",
            content="Gyaan builds AI-native systems from first principles.",
        ),
    ]
    retriever = DocumentRetriever(docs)

    results = retriever.retrieve("kubernetes cluster")

    assert results == []


def test_retrieve_orders_multiple_matching_documents_by_relevance() -> None:
    adr_doc = Document(
        identifier="docs/adr/0001-first-principles.md",
        source_path="docs/adr/0001-first-principles.md",
        content=(
            "Project Gyaan will intentionally avoid AI orchestration "
            "frameworks in its core implementation."
        ),
    )
    glossary_doc = Document(
        identifier="docs/glossary.md",
        source_path="docs/glossary.md",
        content="Gyaan treats the LLM as one component within a larger system.",
    )
    retriever = DocumentRetriever([glossary_doc, adr_doc])

    results = retriever.retrieve("Why does Gyaan avoid agent frameworks?")

    assert results == [adr_doc, glossary_doc]


def test_retrieve_prefers_distinct_matches_over_single_term_repeats() -> None:
    single_term_repeated = Document(
        identifier="docs/repeated.md",
        source_path="docs/repeated.md",
        content="Gyaan Gyaan Gyaan Gyaan Gyaan.",
    )
    multi_term_match = Document(
        identifier="docs/specific.md",
        source_path="docs/specific.md",
        content="Gyaan avoids orchestration frameworks.",
    )
    retriever = DocumentRetriever([single_term_repeated, multi_term_match])

    results = retriever.retrieve("Why does Gyaan avoid frameworks?")

    assert results == [multi_term_match, single_term_repeated]


def test_retrieve_breaks_ties_deterministically_by_identifier() -> None:
    doc_b = Document(
        identifier="docs/b.md",
        source_path="docs/b.md",
        content="Deterministic retrieval is testable.",
    )
    doc_a = Document(
        identifier="docs/a.md",
        source_path="docs/a.md",
        content="Deterministic retrieval is predictable.",
    )

    retriever_one = DocumentRetriever([doc_b, doc_a])
    retriever_two = DocumentRetriever([doc_a, doc_b])

    assert retriever_one.retrieve("deterministic retrieval") == [doc_a, doc_b]
    assert retriever_two.retrieve("deterministic retrieval") == [doc_a, doc_b]


def test_retrieve_returns_empty_for_blank_punctuation_or_stop_words() -> None:
    docs = [
        Document(
            identifier="docs/philosophy.md",
            source_path="docs/philosophy.md",
            content="Gyaan builds AI-native systems from first principles.",
        ),
    ]
    retriever = DocumentRetriever(docs)

    assert retriever.retrieve("") == []
    assert retriever.retrieve("   ") == []
    assert retriever.retrieve("??? --- !!!") == []
    assert retriever.retrieve("what is the and how") == []


def test_retrieve_matches_case_insensitively() -> None:
    doc = Document(
        identifier="docs/philosophy.md",
        source_path="docs/philosophy.md",
        content="Project Gyaan values First Principles.",
    )
    retriever = DocumentRetriever([doc])

    assert retriever.retrieve("FIRST PRINCIPLES") == [doc]
    assert retriever.retrieve("first principles") == [doc]


def test_retrieve_handles_repeated_query_terms_and_document_term_frequency() -> None:
    single_mention = Document(
        identifier="docs/a.md",
        source_path="docs/a.md",
        content="Observability helps engineers understand systems.",
    )
    repeated_mention = Document(
        identifier="docs/b.md",
        source_path="docs/b.md",
        content="Observability matters. Good observability makes debugging easier.",
    )
    retriever = DocumentRetriever([single_mention, repeated_mention])

    assert retriever.retrieve("observability") == [repeated_mention, single_mention]
    assert retriever.retrieve("observability observability") == [
        repeated_mention,
        single_mention,
    ]


def test_retrieve_respects_result_limits() -> None:
    docs = [
        Document(
            identifier=f"docs/doc_{index}.md",
            source_path=f"docs/doc_{index}.md",
            content="Architecture principles for AI systems.",
        )
        for index in range(4)
    ]
    retriever = DocumentRetriever(docs, default_limit=2)

    assert len(retriever.retrieve("architecture")) == 2
    assert len(retriever.retrieve("architecture", limit=1)) == 1
    assert len(retriever.retrieve("architecture", limit=3)) == 3


def test_retrieve_returns_empty_list_for_empty_document_collection() -> None:
    retriever = DocumentRetriever([])

    assert retriever.retrieve("What makes a system AI-native?") == []


def test_retrieve_ignores_documents_with_no_indexable_tokens() -> None:
    stopword_only_doc = Document(
        identifier="docs/stopwords.md",
        source_path="---",
        content="the and is of to",
    )
    valid_doc = Document(
        identifier="docs/valid.md",
        source_path="docs/valid.md",
        content="Deterministic retrieval architecture.",
    )
    retriever = DocumentRetriever([stopword_only_doc, valid_doc])

    assert retriever.retrieve("deterministic") == [valid_doc]


def test_retrieve_rejects_invalid_limits() -> None:
    with pytest.raises(ValueError, match="default_limit must be at least 1"):
        DocumentRetriever([], default_limit=0)

    retriever = DocumentRetriever([])
    with pytest.raises(ValueError, match="limit must be at least 1"):
        retriever.retrieve("architecture", limit=0)


def test_retrieve_selects_relevant_repository_documents() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    documents = load_documents(repo_root)
    retriever = DocumentRetriever(documents)

    results = retriever.retrieve("Why does Gyaan avoid agent frameworks?", limit=2)
    source_paths = [doc.source_path for doc in results]

    assert source_paths == [
        "docs/philosophy.md",
        "docs/adr/0001-first-principles.md",
    ]
