"""Attach a verified structural reference to an answer's ordinary passage sources.

Plain language:
    Show readers when an answer cites the book's organization. Do not expose the
    private contents text or pretend that its page labels are verified locations.
Technical role:
    Validate source numbering and, for public release, recheck the loaded manifest
    identity before appending closed book_structure reference payloads.
"""

import hashlib
import json
from pathlib import Path

from archivist.api.public_sources import PublicSourceError

STRUCTURE_SOURCE_SCHEMA = "archivist.public_sources/2"


def attach_structure_sources(
    payload: dict, result: object, *, manifest_path: Path | None = None
) -> dict:
    references = getattr(result, "structure_sources", ())
    if not references:
        return payload
    sources = list(payload["sources"])
    for reference in references:
        if reference.source_number != len(sources) + 1:
            raise PublicSourceError("structural source numbering mismatch")
        if manifest_path is not None:
            raw = manifest_path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != reference.outline.corpus_manifest_sha256:
                raise PublicSourceError("structural source corpus identity mismatch")
            manifest = json.loads(raw)
            if manifest.get("source", {}).get("sha256") != reference.outline.source_sha256:
                raise PublicSourceError("structural source edition identity mismatch")
        sources.append(reference.reader_reference())
    # Development payloads have no public source schema. Public /2 adds the
    # structural reference variant; passage-only responses retain their /1 shape.
    updated = {**payload, "sources": sources}
    if "source_schema" in payload:
        updated["source_schema"] = STRUCTURE_SOURCE_SCHEMA
    return updated
