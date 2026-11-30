/**
 * Plain language: Highlight matching words in a passage shown by the manuscript viewer.
 *
 * Technical role: Escape the search text before building a case-insensitive regular expression;
 * render matching segments as mark elements without injecting HTML.
 */



export function HighlightedText({ text, query }: { text: string; query: string }) {
  if (!query) return <>{text}</>;
  const escapedQuery = query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const parts = text.split(new RegExp(`(${escapedQuery})`, "gi"));
  return (
    <>
      {parts.map((part, index) =>
        part.toLocaleLowerCase() === query.toLocaleLowerCase() ? <mark key={index}>{part}</mark> : part
      )}
    </>
  );
}
