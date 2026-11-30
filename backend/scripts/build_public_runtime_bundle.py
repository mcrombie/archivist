"""Build a private, self-contained bundle from an explicitly selected corpus.

Plain language:
    Package the selected private source material and search data needed to run the public demo
    on another machine.

Technical role:
    Validate the chosen corpus manifest, stage its required chunks, Chroma collection, and
    edition locators, and create a private runtime archive. Public deployment does not make this
    bundle public source data.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sys
import tarfile
from datetime import datetime, timezone
from pathlib import Path

import chromadb


BASE_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = BASE_DIR / "backend" / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

# The interactive retrieval module opens its legacy Chroma store at import time.
# Bundle preparation must use the offline index checks and only explicit paths.
if str(BASE_DIR / "backend" / "scripts") not in sys.path:
    sys.path.insert(0, str(BASE_DIR / "backend" / "scripts"))
from build_staged_index import (  # noqa: E402
    _float32_vector,
    _verify_collection,
    metadata_for_chunk,
    validate_manifest,
)
from archivist.data_access.corpus import runtime_locator_path, runtime_manifest_path  # noqa: E402
from archivist.api.public_sources import load_locator_index  # noqa: E402


BUNDLE_SCHEMA = "archivist.public_runtime_bundle/1"
DEFAULT_OUTPUT = BASE_DIR / "runtime" / "archivist-public-runtime.tar.gz"
BATCH_SIZE = 100


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def copy_collection(source_collection, destination: Path, chunks: list, required_metadata: dict):
    expected_metadata = {chunk["chunk_id"]: metadata_for_chunk(chunk) for chunk in chunks}
    expected_count = len(expected_metadata)
    records = source_collection.get(
        include=["embeddings", "metadatas"],
    )
    ids = list(records.get("ids") or [])
    embeddings = records.get("embeddings")
    metadatas = list(records.get("metadatas") or [])
    if (embeddings is None or len(ids) != expected_count or len(metadatas) != len(ids)
            or any(len(vector) != 1536 for vector in embeddings)):
        raise RuntimeError("The source collection is incomplete.")
    if source_collection.configuration.get("hnsw", {}).get("space") != "l2":
        raise RuntimeError("The source collection must use L2.")
    collection_metadata = dict(source_collection.metadata or {})
    if any(collection_metadata.get(key) != value for key, value in required_metadata.items()):
        raise RuntimeError("The source collection identity does not match the manifest.")
    expected_vectors = {key: _float32_vector(vector) for key, vector in zip(ids, embeddings, strict=True)}
    _verify_collection(source_collection, expected_metadata, expected_vectors, collection_metadata)

    destination.mkdir(parents=True, exist_ok=True)
    target_client = chromadb.PersistentClient(path=str(destination))
    try:
        target_collection = target_client.create_collection(
            name="manuscript",
            configuration={"hnsw": {"space": "l2"}},
            metadata=collection_metadata,
            embedding_function=None,
        )
        for start in range(0, len(ids), BATCH_SIZE):
            end = start + BATCH_SIZE
            target_collection.add(
                ids=ids[start:end],
                embeddings=embeddings[start:end].tolist(),
                metadatas=metadatas[start:end],
            )
        _verify_collection(target_collection, expected_metadata, expected_vectors, collection_metadata)
    except Exception:
        target_client.close()
        raise
    return target_client, target_collection


def build_bundle(output_path: Path, *, source_root: Path | None = None) -> dict[str, object]:
    source_root = (source_root or Path(os.getenv("ARCHIVIST_DATA_ROOT", str(BASE_DIR)))).resolve()
    output_path = output_path.resolve()
    if not output_path.is_relative_to(BASE_DIR / "runtime"):
        raise RuntimeError("Private bundles must remain under ignored runtime/.")
    chunks_path = source_root / "output" / "chunks.json"
    manifest_path = runtime_manifest_path(source_root)
    locator_path = runtime_locator_path(source_root)
    if output_path.exists():
        raise FileExistsError(f"Refusing to overwrite existing bundle: {output_path}")
    if not chunks_path.is_file() or not manifest_path.is_file():
        raise FileNotFoundError("The private chunks or corpus manifest are unavailable.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
    expected_count = manifest["extraction"]["searchable_chunk_count"]
    if expected_count <= 0 or manifest["store"]["embedded_chunk_count"] != expected_count:
        raise RuntimeError("The selected corpus has no complete verified embedding run.")
    if sha256_file(chunks_path) != manifest["chunks_sha256"]:
        raise RuntimeError("Selected chunks do not match the manifest.")
    selected, _ = validate_manifest(chunks_path, chunks, manifest, collection_name="manuscript")
    load_locator_index(locator_path, manifest_path)
    if not (source_root / "chroma_db" / "chroma.sqlite3").is_file():
        raise FileNotFoundError("The selected corpus index is unavailable.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    staging = (output_path.parent / ".archivist-public-bundle-staging").resolve()
    if staging.parent != output_path.parent.resolve():
        raise RuntimeError("The staging directory escaped the selected output directory.")
    if staging.exists():
        raise FileExistsError(f"Refusing to replace existing staging directory: {staging}")
    staging.mkdir()
    target_client = None
    try:
        staged_chunks = staging / "output" / "chunks.json"
        staged_chunks.parent.mkdir(parents=True)
        staged_chunks.write_bytes(chunks_path.read_bytes())
        (staged_chunks.parent / "corpus_manifest.json").write_bytes(manifest_path.read_bytes())
        (staged_chunks.parent / "edition_locators.json").write_bytes(locator_path.read_bytes())
        manifest_sha256 = sha256_file(manifest_path)
        with chromadb.PersistentClient(path=str(source_root / "chroma_db")) as source_client:
            source_collection = source_client.get_collection(name="manuscript", embedding_function=None)
            target_client, target_collection = copy_collection(source_collection,
                staging / "chroma_db", selected, {
                    "hnsw:space": manifest["store"]["hnsw_space"],
                    "embedding_model": manifest["store"]["embedding_model"],
                    "chunks_sha256": manifest["chunks_sha256"]})

        collection_count = target_collection.count()
        bundle_manifest = {
            "schema": BUNDLE_SCHEMA,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "corpus_manifest_sha256": manifest_sha256,
            "chunks_sha256": sha256_file(staged_chunks),
            "collection_name": "manuscript",
            "collection_count": collection_count,
            "edition_locators_sha256": sha256_file(locator_path),
            "contents": ["chroma_db/", "output/chunks.json", "output/corpus_manifest.json",
                         "output/edition_locators.json"],
        }
        (staging / "runtime_bundle.json").write_text(
            json.dumps(bundle_manifest, indent=2) + "\n",
            encoding="utf-8",
        )
        target_client.close()
        target_client = None
        with tarfile.open(output_path, "w:gz") as archive:
            archive.add(staging / "chroma_db", arcname="chroma_db")
            archive.add(staging / "output", arcname="output")
            archive.add(
                staging / "runtime_bundle.json",
                arcname="runtime_bundle.json",
            )
    finally:
        if target_client is not None:
            target_client.close()
        shutil.rmtree(staging)

    return {
        **bundle_manifest,
        "bundle_path": str(output_path),
        "bundle_sha256": sha256_file(output_path),
        "bundle_bytes": output_path.stat().st_size,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Build a private, gitignored bundle for the single-instance public service."
        )
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Destination .tar.gz; an existing file is never overwritten.",
    )
    parser.add_argument("--source-root", type=Path,
                        help="Staged root containing output/ and a verified chroma_db/.")
    args = parser.parse_args(argv)
    try:
        result = build_bundle(args.output.resolve(), source_root=args.source_root)
    except (FileExistsError, FileNotFoundError, RuntimeError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
