/**
 * Plain language: Display the grouped manuscript passages supplied by the development API.
 *
 * Technical role: Render DisplayGroup records and anchors for each source number, so citations
 * can open the right disclosure within a turn.
 */

import type { DisplayGroup } from "../api/client";
import { scopedSourceAnchor } from "./sourceNavigation";
import { Copy } from "lucide-react";

// Question trail, step 34 of 34 development source view: render supplied passage groups.
// ConversationTurnCard uses this for development passages; structural references use PublicSourcesPanel.
export function GroupedSourcesPanel({
  title,
  groups,
  sourceScopeId
}: {
  title: string;
  groups: DisplayGroup[];
  sourceScopeId?: string;
}) {
  const sourceCount = groups.reduce((count, group) => count + group.source_numbers.length, 0);

  return (
    <section className="sources-block" id={sourceScopeId}>
      <div className="panel-title">
        <h2>{title}</h2>
        <span>{sourceCount} {sourceCount === 1 ? "source" : "sources"}</span>
      </div>
      {groups.length ? (
        <div className="source-stack">
          {groups.map((group, groupIndex) => {
            const sourceNumbers = group.source_numbers.join(" ");
            const sourceLabel = group.source_numbers.map((sourceNumber) => `Source ${sourceNumber}`).join(", ");
            const primarySourceAnchor = sourceScopeId
              ? scopedSourceAnchor(sourceScopeId, group.source_numbers[0])
              : undefined;
            return (
              <details
                id={primarySourceAnchor}
                key={`${sourceNumbers}-${groupIndex}`}
                className="source-card"
                data-source-numbers={sourceNumbers}
              >
                <summary>
                  <strong>{group.citation_labels.join("; ")}</strong>
                  <span>{sourceLabel}</span>
                </summary>
                {sourceScopeId ? group.source_numbers.slice(1).map((sourceNumber) => (
                  <span
                    key={sourceNumber}
                    id={scopedSourceAnchor(sourceScopeId, sourceNumber)}
                    className="sr-only"
                    aria-hidden="true"
                  />
                )) : null}
                <div className="source-card-body">
                  <p>{group.text}</p>
                  <button
                    className="copy-reference"
                    type="button"
                    onClick={() => navigator.clipboard.writeText(sourceLabel)}
                  >
                    <Copy size={14} />
                    Copy source reference
                  </button>
                </div>
              </details>
            );
          })}
        </div>
      ) : (
        <p className="empty-state">No sources.</p>
      )}
    </section>
  );
}
