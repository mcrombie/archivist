"""Check source identity across the repository's layout migration.

Plain language:
    Find today's files without changing the names recorded by earlier evaluations, and catch
    changed or missing source material instead of treating a folder move as proof of sameness.

Technical role:
    Exercise v3/v4 file hashes and Git blob comparisons using the real source inventory and
    temporary repositories with synthetic files. No corpus or model-provider calls are used.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
import subprocess

import pytest

from archivist.config.paths import REPOSITORY_ROOT
from archivist.evaluation import retrieval_authored_v3_evaluation as v3
from archivist.evaluation import retrieval_authored_v4_evaluation as v4


def _git(root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-c", "commit.gpgsign=false", *args],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _write(root: Path, name: str, content: bytes) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def _commit(root: Path, message: str) -> str:
    _git(root, "add", ".")
    _git(root, "commit", "-m", message)
    return _git(root, "rev-parse", "HEAD")


def _historical_checkout(root: Path, source_paths: dict[str, str]) -> str:
    _git(root, "init")
    _git(root, "config", "user.name", "Source identity test")
    _git(root, "config", "user.email", "source-identity@example.invalid")
    _git(root, "config", "core.autocrlf", "false")
    _git(root, "config", "core.hooksPath", str(root / "unused-hooks"))
    for historical_path in source_paths:
        _write(root, historical_path, f"# Synthetic {historical_path}\nVALUE = 1\n".encode())
    return _commit(root, "Synthetic historical layout")


def _copy_to_current_paths(root: Path, source_paths: dict[str, str]) -> None:
    for historical_path, current_path in source_paths.items():
        _write(root, current_path, (root / historical_path).read_bytes())


@pytest.mark.parametrize("evaluator", [v3, v4], ids=["v3", "v4"])
def test_current_source_inventory_is_readable_under_recorded_names(evaluator):
    hashes = evaluator._source_file_hashes(REPOSITORY_ROOT)

    assert hashes and all(name.startswith("src/") for name in hashes)
    for filename in ("corpus.py", "costs.py"):
        current = REPOSITORY_ROOT / "backend/src/archivist/data_access" / filename
        assert hashes[f"src/{filename}"] == hashlib.sha256(current.read_bytes()).hexdigest()


def test_v3_guard_matches_current_files_against_original_git_paths(tmp_path, monkeypatch):
    commit = _historical_checkout(tmp_path, v3._SOURCE_PATHS)
    _copy_to_current_paths(tmp_path, v3._SOURCE_PATHS)
    monkeypatch.setattr(v3, "PRODUCT_COMMIT", commit)

    v3._require_product_source_unchanged(tmp_path)


def test_v3_guard_rejects_changed_current_bytes_despite_unchanged_old_file(tmp_path, monkeypatch):
    commit = _historical_checkout(tmp_path, v3._SOURCE_PATHS)
    _copy_to_current_paths(tmp_path, v3._SOURCE_PATHS)
    monkeypatch.setattr(v3, "PRODUCT_COMMIT", commit)
    _write(tmp_path, "backend/src/archivist/data_access/costs.py", b"VALUE = 2\n")

    with pytest.raises(v3.V3EvaluationError, match="differs from declared product commit"):
        v3._require_product_source_unchanged(tmp_path)


def test_v3_guard_rejects_missing_current_file_instead_of_using_old_copy(tmp_path, monkeypatch):
    commit = _historical_checkout(tmp_path, v3._SOURCE_PATHS)
    _copy_to_current_paths(tmp_path, v3._SOURCE_PATHS)
    monkeypatch.setattr(v3, "PRODUCT_COMMIT", commit)
    (tmp_path / "backend/src/archivist/data_access/costs.py").unlink()

    with pytest.raises(v3.V3EvaluationError, match="source binding src/costs.py"):
        v3._require_product_source_unchanged(tmp_path)


def test_v4_reads_frozen_git_blobs_without_reading_current_worktree(tmp_path):
    commit = _historical_checkout(tmp_path, v4._SOURCE_PATHS)
    original = _git(tmp_path, "rev-parse", f"{commit}:src/costs.py")
    (tmp_path / "src/costs.py").unlink()

    hashes = v4._product_source_hashes(tmp_path, product_commit=commit)

    assert hashes["src/costs.py"] == original
    assert all(name.startswith("src/") for name in hashes)
    assert not (tmp_path / "backend").exists()


@pytest.mark.parametrize("changed", [False, True], ids=["identical-bytes", "changed-bytes"])
def test_v4_compares_relocated_head_blobs_using_original_identity_keys(tmp_path, changed):
    commit = _historical_checkout(tmp_path, v4._SOURCE_PATHS)
    original = v4._product_source_hashes(tmp_path, product_commit=commit)
    _copy_to_current_paths(tmp_path, v4._SOURCE_PATHS)
    if changed:
        _write(tmp_path, "backend/src/archivist/data_access/costs.py", b"VALUE = 2\n")
    _commit(tmp_path, "Synthetic reorganized layout")

    current = v4._head_source_blobs(tmp_path)

    assert current.keys() == original.keys()
    differences = {name for name in current if current[name] != original[name]}
    assert differences == ({"src/costs.py"} if changed else set())


def test_v4_head_does_not_fall_back_to_historical_paths(tmp_path):
    _historical_checkout(tmp_path, v4._SOURCE_PATHS)

    with pytest.raises(v4.V4EvaluationError, match="source commit HEAD omits backend/src/"):
        v4._head_source_blobs(tmp_path)


def test_v4_frozen_product_does_not_fall_back_to_relocated_paths(tmp_path):
    _historical_checkout(tmp_path, v4._SOURCE_PATHS)
    _copy_to_current_paths(tmp_path, v4._SOURCE_PATHS)
    (tmp_path / "src/costs.py").unlink()
    commit = _commit(tmp_path, "Synthetic tree without the original source location")

    with pytest.raises(v4.V4EvaluationError, match="omits src/costs.py"):
        v4._product_source_hashes(tmp_path, product_commit=commit)
