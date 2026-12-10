from pathlib import Path

import pytest

from gyaan.documents import DEFAULT_KNOWLEDGE_PATHS, Document, load_documents


def test_load_documents_loads_curated_markdown_files(tmp_path: Path) -> None:
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    (docs_dir / "philosophy.md").write_text(
        "# Philosophy\n\nBuild from first principles.\r\n",
        encoding="utf-8",
    )
    (docs_dir / "glossary.md").write_text(
        "# Glossary\n\nRetrieval finds relevant knowledge.\n",
        encoding="utf-8",
    )

    documents = load_documents(
        tmp_path,
        paths=["docs/philosophy.md", "docs/glossary.md"],
    )

    assert documents == [
        Document(
            identifier="docs/philosophy.md",
            source_path="docs/philosophy.md",
            content="# Philosophy\n\nBuild from first principles.",
        ),
        Document(
            identifier="docs/glossary.md",
            source_path="docs/glossary.md",
            content="# Glossary\n\nRetrieval finds relevant knowledge.",
        ),
    ]


def test_load_documents_skips_empty_and_whitespace_only_files(
    tmp_path: Path,
) -> None:
    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    (docs_dir / "empty.md").write_text("", encoding="utf-8")
    (docs_dir / "blank.md").write_text("   \n\t\n  ", encoding="utf-8")
    (docs_dir / "valid.md").write_text("Meaningful content.", encoding="utf-8")

    documents = load_documents(
        tmp_path,
        paths=["docs/empty.md", "docs/blank.md", "docs/valid.md"],
    )

    assert documents == [
        Document(
            identifier="docs/valid.md",
            source_path="docs/valid.md",
            content="Meaningful content.",
        )
    ]


def test_load_documents_raises_for_missing_file(tmp_path: Path) -> None:
    with pytest.raises(
        FileNotFoundError,
        match="Knowledge document not found: docs/missing.md",
    ):
        load_documents(tmp_path, paths=["docs/missing.md"])


def test_load_documents_raises_for_missing_root_directory(tmp_path: Path) -> None:
    missing_root = tmp_path / "does-not-exist"

    with pytest.raises(
        FileNotFoundError,
        match="Knowledge root directory not found",
    ):
        load_documents(missing_root)


def test_load_documents_raises_when_root_path_is_a_file(tmp_path: Path) -> None:
    file_root = tmp_path / "file.md"
    file_root.write_text("Not a directory.", encoding="utf-8")

    with pytest.raises(
        NotADirectoryError,
        match="Knowledge root path is not a directory",
    ):
        load_documents(file_root)


def test_load_documents_rejects_empty_or_unsupported_file_types(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="Document path must not be empty"):
        load_documents(tmp_path, paths=["   "])

    notes_file = tmp_path / "notes.txt"
    notes_file.write_text("Plain text file.", encoding="utf-8")

    with pytest.raises(
        ValueError,
        match="Unsupported document file type: notes.txt",
    ):
        load_documents(tmp_path, paths=["notes.txt"])


def test_load_documents_rejects_non_relative_or_escaping_paths(
    tmp_path: Path,
) -> None:
    with pytest.raises(
        ValueError,
        match="Document path must be relative to the knowledge root",
    ):
        load_documents(tmp_path, paths=["../outside.md"])

    with pytest.raises(
        ValueError,
        match="Document path must be relative to the knowledge root",
    ):
        load_documents(tmp_path, paths=["/etc/passwd.md"])


def test_load_documents_rejects_directory_matching_document_path(
    tmp_path: Path,
) -> None:
    dir_as_doc = tmp_path / "docs" / "folder.md"
    dir_as_doc.mkdir(parents=True)

    with pytest.raises(
        OSError,
        match="Knowledge document path is not a regular file: docs/folder.md",
    ):
        load_documents(tmp_path, paths=["docs/folder.md"])


def test_load_documents_rejects_symlink_escaping_root(tmp_path: Path) -> None:
    outside_file = tmp_path / "outside.md"
    outside_file.write_text("Outside root.", encoding="utf-8")

    root_dir = tmp_path / "knowledge"
    root_dir.mkdir()
    symlink_path = root_dir / "escaped.md"
    symlink_path.symlink_to(outside_file)

    with pytest.raises(
        ValueError,
        match="Document path escapes knowledge root: escaped.md",
    ):
        load_documents(root_dir, paths=["escaped.md"])


def test_load_documents_normalizes_stable_identifiers_and_deduplicates(
    tmp_path: Path,
) -> None:
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True)
    (adr_dir / "0001-first-principles.md").write_text(
        "Avoid orchestration frameworks.",
        encoding="utf-8",
    )

    documents = load_documents(
        tmp_path,
        paths=[
            "docs\\adr\\0001-first-principles.md",
            "./docs/adr/0001-first-principles.md",
        ],
    )

    assert len(documents) == 1
    assert documents[0].identifier == "docs/adr/0001-first-principles.md"
    assert documents[0].source_path == "docs/adr/0001-first-principles.md"


def test_load_documents_surfaces_filesystem_read_failures(tmp_path: Path) -> None:
    bad_file = tmp_path / "corrupt.md"
    bad_file.write_bytes(b"\xff\xfe\x00\x00invalid-utf8")

    with pytest.raises(
        OSError,
        match="Failed to read knowledge document 'corrupt.md'",
    ):
        load_documents(tmp_path, paths=["corrupt.md"])


def test_load_documents_loads_default_repository_collection() -> None:
    repo_root = Path(__file__).resolve().parents[1]

    documents = load_documents(repo_root)

    assert [doc.source_path for doc in documents] == list(DEFAULT_KNOWLEDGE_PATHS)
    assert all(doc.content for doc in documents)
