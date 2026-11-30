/**
 * Plain language: Show the full source records used by the earlier development index tools.
 *
 * Technical role: Render SourceChunk disclosures using chunk-derived anchors and internal-ID
 * copy buttons. Public edition references use the separate PublicSourcesPanel view.
 */

import type { SourceChunk } from "../api/client";
import { sourceAnchor } from "./sourceNavigation";
import { Copy } from "lucide-react";

export function DevelopmentSourcesPanel({ title, sources }: { title: string; sources: SourceChunk[] }) {
  return (
    <section className="sources-block">
      <div className="panel-title">
        <h2>{title}</h2>
        <span>{sources.length}</span>
      </div>
      {sources.length ? (
        <div className="source-stack">
          {sources.map((source) => (
            <details id={sourceAnchor(source)} key={sourceAnchor(source)} className="source-card">
              <summary>
                <strong>{source.citation_label}</strong>
                <span>{source.document}</span>
              </summary>
              <div className="source-card-body">
                <p>{source.text}</p>
                <button className="copy-reference" type="button" onClick={() => navigator.clipboard.writeText(source.chunk_ids.join(", "))}>
                  <Copy size={14} />
                  Copy internal reference
                </button>
              </div>
            </details>
          ))}
        </div>
      ) : (
        <p className="empty-state">No sources.</p>
      )}
    </section>
  );
}
