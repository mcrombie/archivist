"""Keep archive descriptions stable when their implementation moves.

Plain language:
    Check the archive list and the built-in manuscript's description using made-up
    files. Missing or damaged records must keep their existing behavior.

Technical role:
    Exercise the existing web_project entry points with temporary paths and a
    substituted collection count. No private corpus or vector database is opened.
"""

import json

import pytest

from archivist.services import web_project


@pytest.fixture
def archive_paths(tmp_path, monkeypatch):
    monkeypatch.setattr(web_project, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(web_project, "LEGACY_CHUNKS_FILE", tmp_path / "output" / "chunks.json")
    monkeypatch.setattr(web_project, "LEGACY_MANUSCRIPT_DIR", tmp_path / "manuscript")
    return tmp_path


@pytest.mark.parametrize("embedded_count", [0, 3])
def test_builtin_description_uses_legacy_files_and_preserves_summary_fields(
    archive_paths, monkeypatch, embedded_count
):
    manuscript = web_project.LEGACY_MANUSCRIPT_DIR
    manuscript.mkdir()
    for filename in ("Zeta.md", "Alpha.md", "notes.txt"):
        (manuscript / filename).write_text("Synthetic source.", encoding="utf-8")
    (manuscript / "nested").mkdir()
    (manuscript / "nested" / "Other.md").write_text("Synthetic source.", encoding="utf-8")
    web_project.write_json(web_project.LEGACY_CHUNKS_FILE, [
        {"document": "Synthetic Chapter.md"},
        {"document": "01_Front Matter.md"},
        {"document": "01_Front Matter.md"},
        {"document": "32_Bibliography.md"},
        {"document": "Synthetic Index.md"},
        {},
    ])
    # A saved record called current must not replace the built-in description.
    web_project.write_json(web_project.manifest_path("current"), {"id": "wrong-record"})

    def collection_count(project_id):
        assert project_id == "current"
        return embedded_count

    monkeypatch.setattr(web_project, "chroma_collection_count", collection_count)
    assert web_project.load_manifest("current") == {
        "id": "current",
        "name": "Cradle of the Empire",
        "created_at": "",
        "updated_at": "",
        "settings": {"ignore_existing_index": True, "consult_existing_index": False},
        "source_files": ["Alpha.md", "Zeta.md"],
        "ignored_documents": ["01_Front Matter.md", "32_Bibliography.md"],
        "existing_index_documents": ["Synthetic Index.md"],
        "stats": {
            "source_files": 2,
            "chunks": 6,
            "searchable_chunks": 3,
            "existing_index_chunks": 1,
        },
        "embedded": embedded_count > 0,
        "embedded_chunks": embedded_count,
        "is_builtin": True,
    }
    assert web_project.load_manifest("Current") == {"id": "wrong-record"}


def test_builtin_description_tolerates_missing_files_without_creating_them(
    archive_paths, monkeypatch
):
    monkeypatch.setattr(web_project, "chroma_collection_count", lambda _project_id: 0)
    result = web_project.current_project_manifest()
    assert result["source_files"] == []
    assert result["ignored_documents"] == []
    assert result["existing_index_documents"] == []
    assert result["stats"] == {
        "source_files": 0, "chunks": 0, "searchable_chunks": 0, "existing_index_chunks": 0,
    }
    assert result["embedded"] is False
    assert result["embedded_chunks"] == 0
    assert list(archive_paths.iterdir()) == []


def test_archive_list_starts_with_builtin_then_sorted_saved_records(
    archive_paths, monkeypatch
):
    builtin = {"id": "current", "name": "Synthetic built-in"}
    monkeypatch.setattr(web_project, "current_project_manifest", lambda: builtin)
    for project_id, record in [
        ("zeta", {"id": "zeta"}), ("alpha", {"id": "alpha"}), ("empty", None),
    ]:
        web_project.write_json(web_project.manifest_path(project_id), record)
    broken = web_project.manifest_path("broken")
    broken.parent.mkdir()
    broken.write_text("{invalid", encoding="utf-8")
    result = web_project.list_projects()
    assert result == [builtin, {"id": "alpha"}, None, {"id": "zeta"}]
    assert result[0] is builtin


def test_archive_list_creates_missing_directory_and_uses_current_configuration(
    archive_paths, monkeypatch
):
    builtin = {"id": "current"}
    monkeypatch.setattr(web_project, "current_project_manifest", lambda: builtin)
    for dirname in ("first-projects", "second-projects"):
        root = archive_paths / dirname
        monkeypatch.setattr(web_project, "PROJECTS_DIR", root)
        assert not root.exists()
        assert web_project.list_projects() == [builtin]
        assert root.is_dir()


@pytest.mark.parametrize("problem", ["encoding", "directory"])
def test_archive_list_does_not_hide_encoding_or_filesystem_errors(
    archive_paths, monkeypatch, problem
):
    monkeypatch.setattr(web_project, "current_project_manifest", lambda: {"id": "current"})
    path = web_project.manifest_path("broken")
    path.parent.mkdir(parents=True)
    if problem == "encoding":
        path.write_bytes(b"\xff")
        expected = UnicodeDecodeError
    else:
        path.mkdir()
        expected = OSError
    with pytest.raises(expected):
        web_project.list_projects()


def test_save_keeps_in_place_timestamp_update_when_writing_fails(archive_paths, monkeypatch):
    monkeypatch.setattr(web_project, "utc_now", lambda: "synthetic-timestamp")
    path = web_project.manifest_path("broken")
    path.mkdir(parents=True)
    record = {"id": "broken", "updated_at": "previous"}
    with pytest.raises(OSError):
        web_project.save_manifest(record)
    assert record == {"id": "broken", "updated_at": "synthetic-timestamp"}


def test_builtin_description_does_not_hide_damaged_passage_json(archive_paths, monkeypatch):
    web_project.LEGACY_CHUNKS_FILE.parent.mkdir()
    web_project.LEGACY_CHUNKS_FILE.write_text("{invalid", encoding="utf-8")

    def unexpected_count(_project_id):
        pytest.fail("Damaged passages should fail before consulting the database.")

    monkeypatch.setattr(web_project, "chroma_collection_count", unexpected_count)
    with pytest.raises(json.JSONDecodeError):
        web_project.current_project_manifest()
