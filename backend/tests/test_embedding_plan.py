"""Plain language:
    Check that index preparation knows how large its inputs are before paying for embeddings and
    stops when required local tokenizer data is unavailable.

Technical role:
    Test complete-input token accounting, oversized-input rejection, and missing-cache handling
    with controlled tokenizer dependencies. The missing-cache case must not attempt a download.
"""

import hashlib
import sys
from types import SimpleNamespace

import pytest

from archivist.documents import embedding_plan as planning


def test_missing_tokenizer_cache_fails_without_attempting_download(monkeypatch):
    monkeypatch.delenv("TIKTOKEN_CACHE_DIR", raising=False)
    with pytest.raises(ValueError, match="predownloaded"):
        planning.embedding_plan([{"text": "synthetic"}])


def test_plan_counts_complete_inputs_and_rejects_oversized_input(tmp_path, monkeypatch):
    cache = b"synthetic cache fixture"
    key = hashlib.sha1(planning.TOKENIZER_URL.encode()).hexdigest()
    (tmp_path / key).write_bytes(cache)
    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", str(tmp_path))
    monkeypatch.setattr(planning, "TOKENIZER_SHA256", hashlib.sha256(cache).hexdigest())
    encoder = SimpleNamespace(encode=lambda text, **kw: list(text))
    monkeypatch.setitem(sys.modules, "tiktoken", SimpleNamespace(get_encoding=lambda name: encoder))
    result = planning.embedding_plan([{"text": "123"}, {"text": "4567"}], batch_size=1)
    assert result["input_tokens"] == 7
    assert result["largest_chunk_tokens"] == 4
    assert result["request_count"] == 2
    assert result["estimated_cost_usd"] == 0.00000014
    with pytest.raises(ValueError, match="8191"):
        planning.embedding_plan([{"text": "x" * 8192}])
