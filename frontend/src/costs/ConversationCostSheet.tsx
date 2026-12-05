/**
 * Plain language: Explain the conversation's estimated cost, what each answer cost, and who
 * pays for the demo.
 *
 * Technical role: Compose CostSheet and AnswerCostList from the supplied turns; show totals
 * and existing explanatory copy without requesting private ledger data.
 */

import type { ChatTurn } from "../conversation/behavior/conversationData";
import { AnswerCostList } from "./AnswerCostList";
import { conversationCostUsd, formatReaderUsd } from "./costDisplay";
import { CostSheet } from "./CostSheet";

export function ConversationCostSheet({
  open,
  turns,
  onClose
}: {
  open: boolean;
  turns: ChatTurn[];
  onClose: () => void;
}) {
  const answered = turns.filter((turn) => turn.turnCostUsd !== undefined).length;

  return (
    <CostSheet
      id="archivist-conversation-cost"
      open={open}
      eyebrow="Behind the answers"
      title="What this conversation cost"
      closeLabel="Close conversation cost"
      describedBy="conversation-cost-note"
      onClose={onClose}
    >
      <section className="reader-cost-summary" aria-label="Conversation total">
        <p className="reader-cost-total">
          <strong>{formatReaderUsd(conversationCostUsd(turns))}</strong>
          <span>
            estimated for {answered} {answered === 1 ? "answer" : "answers"}
          </span>
        </p>
        <p className="reader-cost-assurance">
          The developer pays for this demo's OpenAI usage. Asking questions is free for you.
        </p>
      </section>

      <section className="cost-ledger-section" aria-labelledby="conversation-cost-answers-title">
        <div className="cost-section-heading">
          <span>Answer by answer</span>
          <h3 id="conversation-cost-answers-title">Where it went</h3>
        </div>
        <AnswerCostList turns={turns} reader />
      </section>

      <section className="cost-ledger-section" aria-labelledby="conversation-cost-steps-title">
        <div className="cost-section-heading">
          <span>How it works</span>
          <h3 id="conversation-cost-steps-title">What an answer pays for</h3>
        </div>
        <dl className="reader-cost-steps">
          <div>
            <dt>Finding the passages</dt>
            <dd>
              Archivist turns a question about the book into a search of the manuscript. That
              costs a small fraction of a cent.
            </dd>
          </div>
          <div>
            <dt>Writing the answer</dt>
            <dd>An OpenAI model writes the reply from the passages it found, usually for a few cents.</dd>
          </div>
          <div>
            <dt>Prepared answers</dt>
            <dd>
              A few common questions, such as “What is Cradle of the Empire about?”, have answers
              written in advance and cost nothing.
            </dd>
          </div>
        </dl>
      </section>

      <p className="reader-cost-note" id="conversation-cost-note">
        Figures are estimates based on OpenAI's published prices, so the final bill can differ
        slightly. A new conversation starts again at $0.00.
      </p>
    </CostSheet>
  );
}
