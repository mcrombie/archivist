"""Local token accounting for the existing embedding model; never downloads data.

Plain language:
    Estimate how many tokens and embedding batches prepared passages will need before an index
    is built.

Technical role:
    Verify a local tokenizer cache and count with the embedding model encoding, then report
    batch and size statistics. The helper fails if the required cache is unavailable rather than
    downloading tokenizer data.
"""

from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path

TOKENIZER_URL = "https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken"
TOKENIZER_SHA256 = "223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7"
PRICE_PER_MILLION_USD = 0.02


def embedding_plan(chunks: list[dict], *, batch_size: int = 50) -> dict:
    """Require a verified local cl100k_base cache before importing the tokenizer."""
    cache = os.getenv("TIKTOKEN_CACHE_DIR")
    key = hashlib.sha1(TOKENIZER_URL.encode()).hexdigest()
    path = Path(cache) / key if cache else None
    if (
        not path
        or not path.is_file()
        or hashlib.sha256(path.read_bytes()).hexdigest() != TOKENIZER_SHA256
    ):
        raise ValueError("Set TIKTOKEN_CACHE_DIR to the verified, predownloaded cl100k_base cache")
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    import tiktoken

    encoder = tiktoken.get_encoding("cl100k_base")
    counts = [len(encoder.encode(chunk["text"], disallowed_special=())) for chunk in chunks]
    if not counts or min(counts) < 1 or max(counts) > 8191:
        raise ValueError("Embedding inputs must contain 1 through 8191 tokens")
    if any(sum(counts[i : i + batch_size]) > 300_000 for i in range(0, len(counts), batch_size)):
        raise ValueError("Embedding request exceeds the provider token limit")
    return {
        "model": "text-embedding-3-small",
        "encoding": "cl100k_base",
        "eligible_chunk_count": len(counts),
        "input_tokens": sum(counts),
        "largest_chunk_tokens": max(counts),
        "batch_size": batch_size,
        "request_count": math.ceil(len(counts) / batch_size),
        "automatic_retries": 0,
        "usd_per_million_tokens": PRICE_PER_MILLION_USD,
        "estimated_cost_usd": round(sum(counts) * PRICE_PER_MILLION_USD / 1_000_000, 9),
        "pricing_source": "https://developers.openai.com/api/docs/pricing",
    }
