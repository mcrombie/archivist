/**
 * Plain language: Show the estimated cost of the visible conversation and open its explanation.
 *
 * Technical role: Sum recorded turn costs, apply reader-facing formatting, and expose an
 * accessible dialog trigger without fetching the server ledger.
 */

import type { ChatTurn } from "../conversation/behavior/conversationData";
import { conversationCostUsd, formatReaderUsd } from "./costDisplay";
import { CircleDollarSign } from "lucide-react";
import { useId } from "react";

export function ConversationCostButton({
  turns,
  open,
  onOpen
}: {
  turns: ChatTurn[];
  open: boolean;
  onOpen: () => void;
}) {
  const tooltipId = useId();
  const total = formatReaderUsd(conversationCostUsd(turns));

  return (
    <span className="cost-meter-anchor">
      <button
        type="button"
        className="cost-meter is-conversation"
        aria-label={`What this conversation cost: about ${total}.`}
        aria-describedby={tooltipId}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls="archivist-conversation-cost"
        onClick={onOpen}
      >
        <CircleDollarSign size={16} aria-hidden="true" />
        <span className="cost-meter-copy">
          <small>This conversation</small>
          <strong>{total}</strong>
        </span>
      </button>
      <span role="tooltip" id={tooltipId} className="cost-meter-tooltip">
        About what this conversation's answers have cost in OpenAI usage. The developer pays
        for the demo, so asking questions is free for you.
      </span>
    </span>
  );
}
