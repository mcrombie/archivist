"""Name archive folders and their database collections consistently.

Plain language:
    Turn an archive's name into a predictable folder name and a name for its
    database collection: the group of indexed passages that search will use.

Technical role:
    Share the existing slugify rule between file paths and Chroma collection
    naming. Only the exact project ID current maps to manuscript. These pure
    helpers construct names; they do not read files or open a database.
"""

from __future__ import annotations

import re


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "untitled"


"""Collection name is used to identify the ChromaDB collection for a given project.
Manuscript is the default collection for the current project,
while other projects have a collection name based on their slugified project ID."""
def collection_name(project_id: str) -> str:
    if project_id == "current":
        return "manuscript"
    return f"archivist_{slugify(project_id).replace('-', '_')}"
