"""Give verified book structure its own evidence identity.

Plain language:
    Let an answer cite the book's organization without presenting it as a historical
    passage or inventing a page reference. Keep private filenames out of the reference.
Technical role:
    Bind a verified BookOutline to one support ID and local source number. Supply
    model context and a restricted source payload; perform no retrieval or I/O.
"""

from dataclasses import dataclass

from archivist.documents.book_outline import BookOutline

OUTLINE_ANSWER_POLICY_VERSION = "retrieval-authored-outline-v1"


@dataclass(frozen=True)
class BookStructureSource:
    outline: BookOutline
    source_number: int

    @property
    def unit_id(self) -> str:
        return self.outline.support_id

    @property
    def source_numbers(self) -> tuple[int, ...]:
        return (self.source_number,)

    def to_payload(self) -> dict[str, object]:
        return {
            "support_unit_id": self.unit_id,
            "source_type": "book_structure",
            **self.outline.to_payload(),
        }

    def reader_reference(self) -> dict[str, object]:
        return {
            "kind": "book_structure",
            "source_number": self.source_number,
            "citation_label": "Verified contents outline of the loaded archive",
            "title": "Book structure",
            "description": (
                "Section titles, order, and chapter count checked against the imported documents. "
                "This reference supports the book's organization, not historical claims or page counts."
            ),
        }
