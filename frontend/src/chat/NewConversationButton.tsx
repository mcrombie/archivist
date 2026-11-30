/**
 * Plain language: Let the reader start a fresh conversation once the current request finishes.
 *
 * Technical role: Render the existing responsive button labels, disable while pending, and
 * invoke the parent's reset callback. This component stores no conversation state.
 */

import { Plus } from "lucide-react";

export function NewConversationButton({
  pending,
  onStart
}: {
  pending: boolean;
  onStart: () => void;
}) {
  return (
    <button
      type="button"
      className="new-conversation-button"
      disabled={pending}
      aria-label="Start a new conversation"
      title="Start a new conversation"
      onClick={onStart}
    >
      <Plus size={15} aria-hidden="true" />
      <span className="new-conversation-label-full">Start new conversation</span>
      <span className="new-conversation-label-short" aria-hidden="true">New</span>
    </button>
  );
}
