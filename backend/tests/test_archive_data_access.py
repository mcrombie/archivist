"""Keep archive files and collection names stable as data-access helpers move.

Plain language:
    Check that a project still finds the same files and that missing or damaged
    files behave as before. All written documents are synthetic temporary data.

Technical role:
    Characterize the service's naming, path, JSON, manifest, and chunk-loading
    contracts without reading the private corpus or opening a vector database.
"""

import json
from pathlib import Path

import pytest

from archivist.services import web_project


@pytest.mark.parametrize(
    ("project_id", "slug", "collection"),
    [
        ("County Records", "county-records", "archivist_county_records"),
        (" county_records ", "county-records", "archivist_county_records"),
        ("../County / Records?", "county-records", "archivist_county_records"),
        ("", "untitled", "archivist_untitled"),
        ("!!!", "untitled", "archivist_untitled"),
        ("current", "current", "manuscript"),
        ("Current", "current", "archivist_current"),
        (" current ", "current", "archivist_current"),
    ],
)
def test_project_names_and_reserved_current_id(project_id, slug, collection):
    assert web_project.slugify(project_id) == slug
    assert web_project.collection_name(project_id) == collection


def test_project_paths_follow_configured_directory_without_creating_files(tmp_path, monkeypatch):
    locations = {
        "project_dir": Path(),
        "manifest_path": Path("manifest.json"),
        "chunks_path": Path("chunks.json"),
        "existing_index_path": Path("existing_index_chunks.json"),
        "source_dir": Path("source"),
    }
    # Changing the configured directory must not leave a cached path behind.
    for name in ("first-projects", "second-projects"):
        root = tmp_path / name
        monkeypatch.setattr(web_project, "PROJECTS_DIR", root)
        for helper, suffix in locations.items():
            assert getattr(web_project, helper)(" County Records ") == root / "county-records" / suffix
        assert web_project.project_dir("current") == root / "current"
        assert not root.exists()


def test_missing_json_returns_the_supplied_default_without_writing(tmp_path):
    path = tmp_path / "absent" / "settings.json"
    default = {"synthetic": []}
    assert web_project.read_json(path, default) is default
    assert not path.parent.exists()


@pytest.mark.parametrize("content", [None, False, 0, "", [], {}, {"title": "Synthetic café"}])
def test_existing_json_values_do_not_turn_into_missing_file_defaults(tmp_path, content):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(content), encoding="utf-8")
    assert web_project.read_json(path, "missing") == content


def test_damaged_json_and_invalid_encoding_are_not_hidden_as_missing_files(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{invalid", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        web_project.read_json(path, {})
    path.write_bytes(b"\xff")
    with pytest.raises(UnicodeDecodeError):
        web_project.read_json(path, {})


def test_json_writes_create_parents_preserve_unicode_and_replace_the_file(tmp_path):
    path = tmp_path / "new-project" / "manifest.json"
    web_project.write_json(path, {"title": "Synthetic café", "ready": False})
    assert path.read_text(encoding="utf-8") == (
        '{\n  "title": "Synthetic café",\n  "ready": false\n}'
    )
    assert web_project.read_json(path, None) == {"title": "Synthetic café", "ready": False}
    web_project.write_json(path, {"replacement": True})
    assert web_project.read_json(path, None) == {"replacement": True}


def test_json_io_errors_propagate_and_unserializable_data_keeps_an_existing_file(tmp_path):
    with pytest.raises(OSError):
        web_project.read_json(tmp_path, {})
    with pytest.raises(OSError):
        web_project.write_json(tmp_path, {})
    path = tmp_path / "settings.json"
    path.write_text('{"existing": true}', encoding="utf-8")
    with pytest.raises(TypeError):
        web_project.write_json(path, {"invalid": object()})
    assert path.read_text(encoding="utf-8") == '{"existing": true}'


def test_manifest_load_and_save_keep_existing_service_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(web_project, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(web_project, "utc_now", lambda: "synthetic-timestamp")
    project_id = "County Records"
    with pytest.raises(FileNotFoundError, match="Project not found: County Records"):
        web_project.load_manifest(project_id)
    path = web_project.manifest_path(project_id)
    web_project.write_json(path, {})
    with pytest.raises(FileNotFoundError):
        web_project.load_manifest(project_id)
    manifest = {"id": project_id, "name": "Synthetic project", "updated_at": "old"}
    assert web_project.save_manifest(manifest) is manifest
    assert manifest["updated_at"] == "synthetic-timestamp"
    assert web_project.load_manifest(project_id) == manifest
    path.write_text("{invalid", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        web_project.load_manifest(project_id)
    current = {"id": "current", "name": "Synthetic built-in project"}
    monkeypatch.setattr(web_project, "current_project_manifest", lambda: current)
    assert web_project.load_manifest("current") is current


def test_current_chunks_keep_the_legacy_location_and_other_projects_use_their_own(tmp_path, monkeypatch):
    monkeypatch.setattr(web_project, "PROJECTS_DIR", tmp_path / "projects")
    monkeypatch.setattr(web_project, "LEGACY_CHUNKS_FILE", tmp_path / "output" / "chunks.json")
    assert web_project.load_project_chunks("current") == []
    assert web_project.load_project_chunks("County Records") == []
    assert web_project.load_existing_index_chunks("County Records") == []
    current_chunks = [{"chunk_id": "synthetic-current", "text": "Synthetic current text."}]
    project_chunks = [{"chunk_id": "synthetic-project", "text": "Synthetic project text."}]
    index_chunks = [{"chunk_id": "synthetic-index", "text": "Synthetic index text."}]
    web_project.write_json(web_project.LEGACY_CHUNKS_FILE, current_chunks)
    web_project.write_json(web_project.chunks_path("County Records"), project_chunks)
    web_project.write_json(web_project.existing_index_path("County Records"), index_chunks)
    assert web_project.load_project_chunks("current") == current_chunks
    assert web_project.load_project_chunks("County Records") == project_chunks
    assert web_project.load_existing_index_chunks("County Records") == index_chunks
