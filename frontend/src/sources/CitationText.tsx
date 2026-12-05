/**
 * Plain language: Turn recognized source markers in an answer into buttons that open the
 * corresponding reference, with a short preview.
 *
 * Technical role: Resolve marker numbers against supplied SourceReference records and preserve
 * unresolved text. Clicking delegates to sourceNavigation; this is not fact checking.
 */

import type { SourceReference } from "../api/client";
import { isPublicSource, openSource, scopedSourceAnchor } from "./sourceNavigation";

// Question trail, step 34 of 34 finish: display source markers as reference buttons when
// their numbers resolve. This renders the answer; clicking a citation is a later UI action.
export function CitationText({
  body,
  sources,
  sourceScopeId
}: {
  body: string;
  sources: SourceReference[];
  sourceScopeId?: string;
}) {
  if (!sources.length) return <>{body}</>;
  const sourceByNumber = new Map(sources.map((source) => [source.source_number, source]));
  const parts = body.split(/(\[Source \d+(?:, Source \d+)*\])/g);

  return (
    <>
      {parts.map((part, index) => {
        if (!/^\[Source \d+(?:, Source \d+)*\]$/.test(part)) return part;

        const sourceNumbers = [...part.matchAll(/Source (\d+)/g)].map((match) => Number(match[1]));
        const citedSources = sourceNumbers.map((sourceNumber) => sourceByNumber.get(sourceNumber));
        if (citedSources.some((source) => !source)) return part;

        const resolvedSources = citedSources as SourceReference[];
        const firstSource = resolvedSources[0];
        const excerptText = (
          isPublicSource(firstSource)
            ? firstSource.excerpt ?? firstSource.citation_label
            : firstSource.text
        ).replace(/\s+/g, " ").trim();
        const excerpt = excerptText.slice(0, 220);
        const humanLabels = resolvedSources.map((source) => source.citation_label).join("; ");
        const controlledSourceId = sourceScopeId
          ? scopedSourceAnchor(sourceScopeId, firstSource.source_number)
          : undefined;
        return (
          <button
            key={`${part}-${index}`}
            className="inline-citation"
            type="button"
            aria-label={`Open source: ${humanLabels}`}
            aria-controls={controlledSourceId}
            title={humanLabels}
            onClick={() => openSource(firstSource, sourceScopeId)}
          >
            [{sourceNumbers.join(", ")}]
            <span className="citation-preview" aria-hidden="true">{excerpt}{excerptText.length > 220 ? "…" : ""}</span>
          </button>
        );
      })}
    </>
  );
}
