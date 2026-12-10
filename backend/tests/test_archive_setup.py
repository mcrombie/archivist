"""Keep document preparation stable while its code moves into archive_setup.

Plain language:
    Build small archives from made-up documents and ZIP files. Check their names,
    saved sources, passages, descriptions, and the existing handling of book indexes.

Technical role:
    Characterize the web_project setup entry points with temporary directories and
    a substituted clock. Real local importers run; provider/database clients must not.
"""

import io
import zipfile
from pathlib import Path

import pytest

from archivist.services import web_project


@pytest.fixture
def setup_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(web_project, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(web_project, "utc_now", lambda: "synthetic-time")

    def unexpected_client():
        pytest.fail("Archive preparation must not create a provider or database client.")

    monkeypatch.setattr(web_project, "openai_client", unexpected_client)
    monkeypatch.setattr(web_project, "chroma_client", unexpected_client)
    return tmp_path


def zip_bytes(entries):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in entries:
            archive.writestr(name, content)
    return buffer.getvalue()


@pytest.mark.parametrize(("raw", "expected"), [
    ("../folder/notes?.md", "notes_.md"),
    ("  Family Notes (1).txt  ", "Family Notes (1).txt"),
    ("café.md", "caf_.md"),
    ("", "upload.md"),
    ("   ", "upload.md"),
])
def test_filename_cleanup_preserves_existing_names(raw, expected):
    assert web_project.safe_filename(raw) == expected


@pytest.mark.parametrize(("name", "expected"), [
    ("INDEX.md", True),
    ("Name_index-2.md", True),
    ("General Index.txt", True),
    ("reindex.md", False),
    ("indexical.md", False),
    ("index/notes.md", False),
])
def test_index_filename_detection_uses_word_boundaries(name, expected):
    assert web_project.is_index_document_name(name) is expected


@pytest.mark.parametrize(("filename", "text", "expected"), [
    ("notes.md", "# General Index\n\nSynthetic entries.", True),
    ("notes.md", "# Index of Names\n\nSynthetic entries.", True),
    ("notes.md", "# Ordinary Notes\n\nAn index is mentioned here.", False),
    ("Index.md", "# Ordinary Notes\n\nSynthetic text.", True),
])
def test_index_detection_accepts_a_heading_or_filename(filename, text, expected):
    assert web_project.is_index_document(Path(filename), text) is expected


@pytest.mark.parametrize("filename", ["Notes.MD", "Notes.txt", "Notes.docx", "Notes.pdf"])
def test_supported_uploads_are_saved_byte_for_byte(setup_paths, filename):
    content = b"Synthetic bytes; parsing happens in a separate operation."
    assert web_project.copy_upload_to_source("County Records", filename, content) == [filename]
    assert (web_project.source_dir("County Records") / filename).read_bytes() == content


def test_unsupported_upload_fails_before_creating_source_directory(setup_paths):
    with pytest.raises(ValueError, match="Unsupported file type: notes.exe"):
        web_project.copy_upload_to_source("County Records", "notes.exe", b"synthetic")
    assert not web_project.PROJECTS_DIR.exists()


def test_zip_keeps_supported_members_and_flattens_paths(setup_paths):
    content = zip_bytes([
        ("folder/", ""),
        ("folder/first.md", "First synthetic document."),
        ("../../outside.txt", "Synthetic text stays in the archive."),
        ("one/unique.md", "A synthetic document."),
        ("ignore.png", "Not a supported document."),
        ("nested.zip", "Nested ZIP files are skipped."),
    ])
    stored = web_project.copy_upload_to_source("County Records", "Packet?.ZIP", content)
    assert stored == [str(Path("Packet_") / name) for name in (
        "first.md", "outside.txt", "unique.md",
    )]
    root = web_project.source_dir("County Records")
    assert (root / "Packet_.ZIP").read_bytes() == content
    assert (root / "Packet_" / "unique.md").read_text() == "A synthetic document."
    assert (root / "Packet_" / "outside.txt").read_text() == "Synthetic text stays in the archive."
    assert not (setup_paths / "outside.txt").exists()
    assert sorted(p.name for p in (root / "Packet_").iterdir()) == [
        "first.md", "outside.txt", "unique.md",
    ]


@pytest.mark.parametrize("names", [
    ("one/chapter.md", "two/chapter.md"),
    ("one/Chapter.md", "two/chapter.md"),
    ("chapter?.md", "chapter!.md"),
    ("chapter.md", "chapter.txt"),
])
def test_zip_rejects_colliding_names_before_extracting_any_document(setup_paths, names):
    content = zip_bytes([(name, "Invented source") for name in names])
    with pytest.raises(ValueError, match="Duplicate document name"):
        web_project.copy_upload_to_source("County Records", "packet.zip", content)
    assert list((web_project.source_dir("County Records") / "packet").iterdir()) == []


@pytest.mark.parametrize("second_name", ["notes.md", "NOTES.MD", "notes.txt"])
def test_second_upload_cannot_overwrite_or_reuse_a_document_identity(setup_paths, second_name):
    web_project.copy_upload_to_source("County Records", "notes.md", b"First source")
    with pytest.raises(ValueError, match="Duplicate"):
        web_project.copy_upload_to_source("County Records", second_name, b"Second source")
    assert (web_project.source_dir("County Records") / "notes.md").read_bytes() == b"First source"


def test_documents_in_separate_zips_cannot_reuse_a_chunk_identity(setup_paths):
    web_project.copy_upload_to_source("County Records", "one.zip", zip_bytes([("notes.md", "First")]))
    with pytest.raises(ValueError, match="Duplicate document name"):
        web_project.copy_upload_to_source("County Records", "two.zip", zip_bytes([("notes.md", "Second")]))
    assert (web_project.source_dir("County Records") / "one" / "notes.md").read_text() == "First"


def test_invalid_zip_preserves_the_uploaded_file_and_raises(setup_paths):
    with pytest.raises(zipfile.BadZipFile):
        web_project.copy_upload_to_source("County Records", "broken.zip", b"not a zip")
    root = web_project.source_dir("County Records")
    assert (root / "broken.zip").read_bytes() == b"not a zip"
    assert (root / "broken").is_dir()


def test_unique_identifier_uses_available_suffix_without_creating_a_directory(setup_paths):
    assert web_project.unique_project_id(" County Records ") == "county-records"
    assert web_project.unique_project_id("!!!") == "untitled"
    assert not web_project.PROJECTS_DIR.exists()
    web_project.project_dir("county-records").mkdir(parents=True)
    web_project.project_dir("county-records-2").write_text("Existing file.")
    assert web_project.unique_project_id("County Records") == "county-records-3"
    assert not web_project.project_dir("county-records-3").exists()


@pytest.mark.parametrize("ignore_index", [True, False])
@pytest.mark.parametrize("consult_index", [True, False])
def test_build_prepares_sources_passages_and_manifest_with_existing_index_rules(
    setup_paths, monkeypatch, ignore_index, consult_index
):
    times = iter(["created-time", "initial-update-time", "saved-time"])
    monkeypatch.setattr(web_project, "utc_now", lambda: next(times))
    uploads = [
        ("ordinary.txt", b"Synthetic diary\n\nA short invented entry."),
        ("notes.md", b"# Synthetic Chapter\n\nA made-up passage.\n\nAnother passage.\n\nIndex\n\nPlace, 1"),
        ("General Index.md", b"# General Index\n\nPlaces, 1"),
        ("32_Bibliography.md", b"# Sources\n\nA synthetic source."),
    ]
    result = web_project.build_project(" County Records ", uploads, ignore_index, consult_index)
    assert result == {
        "id": "county-records",
        "name": "County Records",
        "created_at": "created-time",
        "updated_at": "saved-time",
        "settings": {"ignore_existing_index": ignore_index, "consult_existing_index": consult_index},
        "source_files": [name for name, _content in uploads],
        "ignored_documents": (
            ["32_Bibliography.md", "General Index.md", "notes Existing Index.md"]
            if ignore_index else ["32_Bibliography.md"]
        ),
        "existing_index_documents": ["General Index.md", "notes Existing Index.md"],
        "stats": {
            "source_files": 4,
            "chunks": 4 if ignore_index else 6,
            "searchable_chunks": 2 if ignore_index else 4,
            "existing_index_chunks": 2,
        },
        "embedded": False,
        "embedded_chunks": 0,
        "is_builtin": False,
    }
    assert web_project.load_manifest(result["id"]) == result
    for name, content in uploads:
        assert (web_project.source_dir(result["id"]) / name).read_bytes() == content
    chunks = web_project.load_project_chunks(result["id"])
    assert len({chunk["chunk_id"] for chunk in chunks}) == len(chunks)
    assert [chunk["document"] for chunk in chunks] == (
        ["notes.md", "ordinary.txt"] if ignore_index else
        ["General Index.md", "notes.md", "notes Existing Index.md", "ordinary.txt"]
    )
    assert [chunk["document"] for chunk in web_project.load_existing_index_chunks(result["id"])] == [
        "General Index.md", "notes Existing Index.md",
    ]
    assert next(c for c in chunks if c["document"] == "notes.md")["text"] == (
        "A made-up passage.\n\nAnother passage."
    )


def test_build_uses_current_root_and_preserves_an_existing_archive(setup_paths, monkeypatch):
    uploads = [("notes.md", b"# Synthetic Notes\n\nAn invented passage.")]
    first = web_project.build_project("County Records", uploads, True, False)
    first_files = {p: p.read_bytes() for p in web_project.project_dir(first["id"]).rglob("*") if p.is_file()}
    second = web_project.build_project("County Records", uploads, True, False)
    assert second["id"] == "county-records-2"
    assert all(p.read_bytes() == content for p, content in first_files.items())
    monkeypatch.setattr(web_project, "PROJECTS_DIR", setup_paths / "another-root")
    third = web_project.build_project("County Records", uploads, True, False)
    assert third["id"] == "county-records"
    assert web_project.manifest_path(third["id"]).is_file()


def test_failed_import_keeps_existing_partial_files_without_a_manifest(setup_paths):
    with pytest.raises(zipfile.BadZipFile):
        web_project.build_project("Broken", [("broken.docx", b"invalid docx")], True, False)
    assert (web_project.source_dir("broken") / "broken.docx").read_bytes() == b"invalid docx"
    assert not web_project.manifest_path("broken").exists()
    assert not web_project.chunks_path("broken").exists()


def test_empty_service_input_keeps_existing_defaults(setup_paths):
    result = web_project.build_project("   ", [], True, False)
    assert result["id"] == "untitled"
    assert result["name"] == "untitled"
    assert result["source_files"] == []
    assert result["stats"] == {
        "source_files": 0, "chunks": 0, "searchable_chunks": 0, "existing_index_chunks": 0,
    }
    assert web_project.load_project_chunks("untitled") == []
    assert web_project.load_existing_index_chunks("untitled") == []
