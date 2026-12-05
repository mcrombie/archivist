/**
 * Plain language: Display the edition references and optional excerpts supplied to a public reader.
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
  return (
    <section className="sources-block public-sources-block" id={sourceScopeId}>
      <div className="panel-title">
        <h2>Edition references</h2>
        <span>
          {sources[0]?.edition.name ?? "Edition references"} · {sources.length} {sources.length === 1 ? "source" : "sources"}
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
              <span>Source {source.source_number} · {source.locator.label}</span>
            </summary>
            <div className="source-card-body">
              <p className="public-edition-label">{source.edition.name}</p>
              {source.excerpt ? (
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
                Copy edition reference
              </button>
            </div>
          </details>
        ))}
      </div>
    </section>
  );
}
