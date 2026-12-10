from collections.abc import Sequence

from gyaan.documents import Document

DEFAULT_MAX_CONTEXT_CHARS = 6000


def assemble_context(
    documents: Sequence[Document],
    max_chars: int = DEFAULT_MAX_CONTEXT_CHARS,
) -> str | None:
    """Format retrieved documents into a bounded, source-attributed context string."""
    if max_chars < 1:
        raise ValueError("max_chars must be at least 1")

    if not documents:
        return None

    sections: list[str] = []
    seen_identifiers: set[str] = set()
    seen_entries: set[tuple[str, str]] = set()
    current_length = 0

    for document in documents:
        content = document.content.strip()
        source_path = document.source_path.strip()
        if not content or not source_path:
            continue

        if document.identifier in seen_identifiers:
            continue
        entry_key = (source_path, content)
        if entry_key in seen_entries:
            continue

        seen_identifiers.add(document.identifier)
        seen_entries.add(entry_key)

        separator_length = 2 if sections else 0
        remaining = max_chars - current_length - separator_length
        header = f"Source: {source_path}\n\n"

        if remaining <= len(header):
            break

        full_section = f"{header}{content}"
        if len(full_section) <= remaining:
            sections.append(full_section)
            current_length += separator_length + len(full_section)
        elif not sections:
            available_content_chars = remaining - len(header)
            truncated_content = content[:available_content_chars].rstrip()
            if truncated_content:
                sections.append(f"{header}{truncated_content}")
            break
        else:
            break

    if not sections:
        return None

    return "\n\n".join(sections)
