/**
 * Plain language: Show answer or index-entry paragraphs with clickable citations when matching
 * source references are available.
 *
 * Technical role: Split the supplied body on blank lines and delegate citation rendering to
 * CitationText; display the supplied empty message when there is no body.
 */

import type { SourceReference } from "../api/client";
import { CitationText } from "./CitationText";
import { BookOpen } from "lucide-react";

export function CitedTextPanel({
  title,
  body,
  empty,
  sources = [],
  sourceScopeId
}: {
  title: string;
  body: string;
  empty: string;
  sources?: SourceReference[];
  sourceScopeId?: string;
}) {
  const paragraphs = body ? body.split(/\n{2,}/) : [];
  return (
    <section className="output-block">
      <div className="panel-title">
        <h2>{title}</h2>
        <BookOpen size={17} />
      </div>
      {body ? (
        <div className="answer-copy">
          {paragraphs.map((paragraph, index) => (
            <p key={index}>
              <CitationText body={paragraph} sources={sources} sourceScopeId={sourceScopeId} />
            </p>
          ))}
        </div>
      ) : <p className="empty-state">{empty}</p>}
    </section>
  );
}
