/**
 * Plain language: Connect a citation click to the matching source card and reveal it for reading.
 *
 * Technical role: Distinguish public references, derive stable anchors, open containing details
 * elements, focus their summary, and scroll with reduced-motion support.
 */

import type { PublicSource, SourceChunk, SourceReference } from "../api/client";

export function isPublicSource(source: SourceReference): source is PublicSource {
  return "kind" in source && (source.kind === "public_locator" || source.kind === "book_structure");
}

export function sourceAnchor(source: SourceChunk) {
  return `source-${source.chunk_ids.join("-").replace(/[^a-z0-9_-]/gi, "-")}`;
}

export function scopedSourceAnchor(scopeId: string, sourceNumber: number) {
  return `${scopeId}-source-${sourceNumber}`;
}

export function openSource(source: SourceReference, sourceScopeId?: string) {
  const anchor = sourceScopeId
    ? document.getElementById(scopedSourceAnchor(sourceScopeId, source.source_number))
    : document.querySelector<HTMLElement>(`[data-source-numbers~="${source.source_number}"]`)
      ?? (
        isPublicSource(source)
          ? null
          : document.getElementById(sourceAnchor(source))
      );
  const details = anchor instanceof HTMLDetailsElement
    ? anchor
    : anchor?.closest<HTMLDetailsElement>("details");
  let disclosure = details;
  while (disclosure) {
    disclosure.open = true;
    disclosure = disclosure.parentElement?.closest<HTMLDetailsElement>("details") ?? null;
  }
  const summary = details?.querySelector<HTMLElement>("summary");
  summary?.focus({ preventScroll: true });
  const behavior: ScrollBehavior = window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ? "auto"
    : "smooth";
  details?.scrollIntoView({ behavior, block: "center" });
}
