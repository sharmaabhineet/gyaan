import re
from collections import Counter
from collections.abc import Sequence

from gyaan.documents import Document

STOP_WORDS: frozenset[str] = frozenset(
    {
        "a",
        "about",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "how",
        "in",
        "into",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "s",
        "should",
        "so",
        "that",
        "the",
        "their",
        "them",
        "then",
        "there",
        "these",
        "they",
        "this",
        "to",
        "was",
        "we",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "will",
        "with",
    }
)

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    """Normalize text to lowercase alphanumeric tokens without common stop words."""
    raw_tokens = _TOKEN_PATTERN.findall(text.lower())
    return [token for token in raw_tokens if token not in STOP_WORDS]


class DocumentRetriever:
    """Deterministic lexical retriever over an in-memory collection of documents.

    Documents are scored by:
    1. Number of distinct query terms present in the document (descending).
    2. Total occurrences of matched query terms in the document (descending).
    3. Document identifier (ascending) as a deterministic tie-breaker.
    """

    def __init__(
        self,
        documents: Sequence[Document],
        default_limit: int = 3,
    ) -> None:
        if default_limit < 1:
            raise ValueError("default_limit must be at least 1")

        self._documents = tuple(documents)
        self._default_limit = default_limit

    def retrieve(
        self,
        question: str,
        limit: int | None = None,
    ) -> list[Document]:
        effective_limit = self._default_limit if limit is None else limit
        if effective_limit < 1:
            raise ValueError("limit must be at least 1")

        query_terms = set(tokenize(question))
        if not query_terms or not self._documents:
            return []

        scored_documents: list[tuple[int, int, str, Document]] = []

        for document in self._documents:
            document_tokens = tokenize(f"{document.source_path} {document.content}")
            if not document_tokens:
                continue

            token_counts = Counter(document_tokens)
            matched_terms = [term for term in query_terms if term in token_counts]
            if not matched_terms:
                continue

            distinct_matches = len(matched_terms)
            total_occurrences = sum(token_counts[term] for term in matched_terms)
            scored_documents.append(
                (
                    -distinct_matches,
                    -total_occurrences,
                    document.identifier,
                    document,
                )
            )

        scored_documents.sort(key=lambda item: (item[0], item[1], item[2]))
        return [item[3] for item in scored_documents[:effective_limit]]
