"""Build a private bundle with synthetic vectors only; no provider access.

Plain language:
    Check that the deployment bundle contains only the selected corpus and can be built without
    contacting the model provider.

Technical role:
    Use temporary corpus files and synthetic Chroma vectors to test import-time inactivity,
    bundle contents, exclusion of unrelated data, and refusal of an unembedded corpus.
"""

import hashlib
import importlib.util
import json
import tarfile
import subprocess
import sys
from pathlib import Path

import chromadb
import pytest

from archivist.documents.edition_locators import PUBLISHED_EDITION_ID, PUBLISHED_PDF_SHA256
from test_published_pdf import make_publication
from test_staged_index import _write_corpus, staged_index

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "runtime_bundle", ROOT / "backend/scripts/build_public_runtime_bundle.py"
)
bundle = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bundle)


def test_importing_bundle_tool_does_not_open_any_chroma_store():
    script = """
import importlib.util
from unittest.mock import patch
from pathlib import Path
path = Path('backend/scripts/build_public_runtime_bundle.py').resolve()
spec = importlib.util.spec_from_file_location('isolated_bundle_import', path)
module = importlib.util.module_from_spec(spec)
with patch('chromadb.PersistentClient', side_effect=AssertionError('unexpected index open')):
    spec.loader.exec_module(module)
"""
    result = subprocess.run([sys.executable, "-B", "-c", script], cwd=ROOT,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_bundle_uses_selected_corpus_and_excludes_unrelated_data(tmp_path, monkeypatch):
    manifest_path, locators = make_publication(tmp_path)
    artifact = json.loads(locators.read_text())
    synthetic = tmp_path / "synthetic-input"
    synthetic.mkdir()
    chunks_path, source_manifest = _write_corpus(synthetic)
    manifest = json.loads(source_manifest.read_text())
    manifest["source"] = {"kind": "pdf", "sha256": PUBLISHED_PDF_SHA256}
    manifest["publication"] = {"edition_id": PUBLISHED_EDITION_ID}
    manifest["store"]["embedded_chunk_count"] = 1
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    output = manifest_path.parent
    (output / "chunks.json").write_bytes(chunks_path.read_bytes())
    (output / "page_provenance.private.json").write_text("must not ship")
    artifact["edition"]["corpus_manifest_sha256"] = hashlib.sha256(
        manifest_path.read_bytes()
    ).hexdigest()
    artifact["locators"][0]["chunk_id"] = "01_Chapter_001"
    locators.write_text(json.dumps(artifact), encoding="utf-8")
    selected = json.loads(chunks_path.read_text())[0]
    with chromadb.PersistentClient(path=str(tmp_path / "chroma_db")) as client:
        corpus = client.create_collection(
            "manuscript",
            embedding_function=None,
            configuration={"hnsw": {"space": "l2"}},
            metadata={
                "hnsw:space": "l2",
                "embedding_model": "text-embedding-3-small",
                "chunks_sha256": manifest["chunks_sha256"],
            },
        )
        corpus.add(
            ids=[selected["chunk_id"]],
            embeddings=[[0.25] * 1536],
            metadatas=[staged_index.metadata_for_chunk(selected)],
        )
        client.create_collection("unrelated_collection", embedding_function=None)
    monkeypatch.setattr(bundle, "BASE_DIR", tmp_path)
    archive = tmp_path / "runtime" / "synthetic.tar.gz"
    result = bundle.build_bundle(archive, source_root=tmp_path)
    assert result["collection_count"] == 1
    with tarfile.open(archive) as tar:
        names = tar.getnames()
        assert "output/corpus_manifest.json" in names
        assert "output/edition_locators.json" in names
        assert not any("provenance" in name for name in names)
        assert not any(name.startswith("manuscript/") for name in names)
    with pytest.raises(FileExistsError):
        bundle.build_bundle(archive, source_root=tmp_path)


def test_bundle_refuses_unembedded_corpus_before_creating_store(tmp_path, monkeypatch):
    manifest_path, _ = make_publication(tmp_path)
    data = json.loads(manifest_path.read_text())
    data["store"] = {"embedded_chunk_count": 0}
    manifest_path.write_text(json.dumps(data))
    (manifest_path.parent / "chunks.json").write_text("[]")
    monkeypatch.setattr(bundle, "BASE_DIR", tmp_path)
    with pytest.raises(RuntimeError, match="embedding run"):
        bundle.build_bundle(tmp_path / "runtime" / "rejected.tar.gz", source_root=tmp_path)
    assert not (tmp_path / "chroma_db").exists()
