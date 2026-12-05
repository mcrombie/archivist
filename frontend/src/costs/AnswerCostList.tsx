/**
 * Plain language: List the recorded cost or current status of each question in a conversation.
 *
 * Technical role: Derive labels from ChatTurn status and optional cost values, with distinct
 * reader and ledger precision. This view does not estimate missing usage.
 */

import type { ChatTurn } from "../conversation/behavior/conversationData";
import { formatReaderUsd, formatTurnCost } from "./costDisplay";

function answerCostLabel(turn: ChatTurn, reader: boolean) {
  if (turn.status === "pending") return "Answering…";
  if (turn.turnCostUsd === undefined) return turn.status === "error" ? "Not answered" : "Not recorded";
  if (reader) return turn.turnCostUsd === 0 ? "Free" : formatReaderUsd(turn.turnCostUsd);
  return formatTurnCost(turn.turnCostUsd);
}

export function AnswerCostList({ turns, reader }: { turns: ChatTurn[]; reader: boolean }) {
  if (!turns.length) {
    return <p className="cost-ledger-empty">No questions yet in this conversation.</p>;
  }
  return (
    <ol className="answer-cost-list">
      {turns.map((turn) => (
        <li key={turn.id} className={turn.turnCostUsd === 0 ? "is-free" : undefined}>
          <span className="answer-cost-question">{turn.question}</span>
          <strong className="answer-cost-value">{answerCostLabel(turn, reader)}</strong>
        </li>
      ))}
    </ol>
  );
}
