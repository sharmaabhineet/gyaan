from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

DEFAULT_KNOWLEDGE_PATHS: tuple[str, ...] = (
    "docs/philosophy.md",
    "docs/adr/0001-first-principles.md",
    "docs/glossary.md",
    "docs/roadmap.md",
)

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({".md"})


@dataclass(frozen=True)
class Document:
    identifier: str
    source_path: str
    content: str


def _normalize_relative_path(relative_path: str) -> str:
    stripped = relative_path.strip().replace("\\", "/")
    if not stripped:
        raise ValueError("Document path must not be empty")

    posix_path = PurePosixPath(stripped)
    if posix_path.is_absolute() or ".." in posix_path.parts:
        raise ValueError(
            f"Document path must be relative to the knowledge root: {relative_path}"
        )

    suffix = posix_path.suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported document file type: {relative_path}")

    return posix_path.as_posix()


def load_documents(
    root_path: str | Path,
    paths: Sequence[str] = DEFAULT_KNOWLEDGE_PATHS,
) -> list[Document]:
    """Load a curated collection of Markdown documents from root_path."""
    base_path = Path(root_path)
    if not base_path.exists():
        raise FileNotFoundError(f"Knowledge root directory not found: {base_path}")
    if not base_path.is_dir():
        raise NotADirectoryError(f"Knowledge root path is not a directory: {base_path}")

    resolved_root = base_path.resolve()
    documents: list[Document] = []
    seen_paths: set[str] = set()

    for raw_path in paths:
        normalized_path = _normalize_relative_path(raw_path)
        if normalized_path in seen_paths:
            continue
        seen_paths.add(normalized_path)

        file_path = base_path / normalized_path
        if not file_path.exists():
            raise FileNotFoundError(f"Knowledge document not found: {normalized_path}")
        if not file_path.is_file():
            raise OSError(
                f"Knowledge document path is not a regular file: {normalized_path}"
            )

        resolved_file = file_path.resolve()
        if not resolved_file.is_relative_to(resolved_root):
            raise ValueError(f"Document path escapes knowledge root: {normalized_path}")

        try:
            raw_content = file_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise OSError(
                f"Failed to read knowledge document '{normalized_path}': {exc}"
            ) from exc

        content = raw_content.replace("\r\n", "\n").strip()
        if not content:
            continue

        documents.append(
            Document(
                identifier=normalized_path,
                source_path=normalized_path,
                content=content,
            )
        )

    return documents
