/**
 * Plain language: Display passage locations or a clearly labeled book-structure reference.
 *
 * Technical role: Render PublicSource records with turn-scoped anchors and citation-copy buttons.
 * The backend decides which locations and excerpts may be disclosed.
 */

import type { PublicSource } from "../api/client";
import { scopedSourceAnchor } from "./sourceNavigation";
import { Copy } from "lucide-react";

// Question trail, step 34 of 34 source view: show the public references supplied by the server.
// ConversationTurnCard renders this inside its expandable Sources section.
export function PublicSourcesPanel({
  sources,
  sourceScopeId
}: {
  sources: PublicSource[];
  sourceScopeId: string;
}) {
  const hasStructure = sources.some((source) => source.kind === "book_structure");
  const editionSource = sources.find((source) => source.kind === "public_locator");
  return (
    <section className="sources-block public-sources-block" id={`${sourceScopeId}-references`}>
      <div className="panel-title">
        <h2>{hasStructure ? "Source references" : "Edition references"}</h2>
        <span>
          {editionSource?.edition.name ?? "Verified book structure"} · {sources.length} {sources.length === 1 ? "source" : "sources"}
        </span>
      </div>
      <div className="source-stack">
        {sources.map((source) => (
          <details
            id={scopedSourceAnchor(sourceScopeId, source.source_number)}
            key={source.source_number}
            className="source-card public-source-card"
            data-source-numbers={source.source_number}
          >
            <summary>
              <strong>{source.title}</strong>
              <span>Source {source.source_number} · {source.kind === "book_structure" ? "Contents outline" : source.locator.label}</span>
            </summary>
            <div className="source-card-body">
              {source.kind === "public_locator" && <p className="public-edition-label">{source.edition.name}</p>}
              {source.kind === "book_structure" ? (
                <p>{source.description}</p>
              ) : source.excerpt ? (
                <blockquote>{source.excerpt}</blockquote>
              ) : (
                <p className="public-source-location-only">
                  This reference is shown by location without a quoted excerpt.
                </p>
              )}
              <button
                className="copy-reference"
                type="button"
                onClick={() => navigator.clipboard.writeText(source.citation_label)}
              >
                <Copy size={14} />
                {source.kind === "book_structure" ? "Copy structure reference" : "Copy edition reference"}
              </button>
            </div>
          </details>
        ))}
      </div>
    </section>
  );
}
