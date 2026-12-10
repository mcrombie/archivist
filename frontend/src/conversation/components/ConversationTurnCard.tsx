/**
 * Plain language: Show one question and its answer, waiting state, or error, together with
 * citations and the options that belong to that turn.
 *
 * Technical role: Render a ChatTurn snapshot and its progressive claims; delegate copy/retry
 * actions to the parent and source presentation to the sources components.
 */

import { answerPolicyLabel } from "../../api/client";
import type { ProgressiveCheckedClaim } from "../../api/client";
import { formatTurnCost } from "../../costs/costDisplay";
import { answerFacetSummary } from "../../modes/answerFacets";
import { archivistModeSummary, authoredFallbackNotice, modeHasOverrides } from "../../modes/modes";
import { ProgressStatusIndicator } from "../../shared/ProgressStatusIndicator";
import { CitationText } from "../../sources/CitationText";
import { GroupedSourcesPanel } from "../../sources/GroupedSourcesPanel";
import { CitedTextPanel } from "../../sources/CitedTextPanel";
import { PublicSourcesPanel } from "../../sources/PublicSourcesPanel";
import { isPublicSource } from "../../sources/sourceNavigation";
import type { ChatTurn } from "../behavior/conversationData";
import { formatProgressiveElapsed } from "../behavior/answerDelivery";
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  ChevronDown,
  CircleDollarSign,
  Copy,
  Library,
  Loader2,
  RotateCcw,
  X
} from "lucide-react";

const QUESTION_STEPS = [
  "Understanding your question...",
  "Choosing the right response path...",
  "Preparing Archivist's response...",
  "Checking the response..."
];

function groupedProgressiveClaims(claims: readonly ProgressiveCheckedClaim[]) {
  const groups: Array<{ paragraph: number; claims: ProgressiveCheckedClaim[] }> = [];
  for (const claim of claims) {
    const current = groups[groups.length - 1];
    if (!current || current.paragraph !== claim.paragraph) {
      groups.push({ paragraph: claim.paragraph, claims: [claim] });
    } else {
      current.claims.push(claim);
    }
  }
  return groups;
}

// Question trail, step 33 of 34 entry: render the supplied pending, failed, or completed turn.
// A completed answer reaches step 34; Complete waiting labels are timed UI messages.
export function ConversationTurnCard({
  turn,
  turnNumber,
  copied,
  onCopy,
  onRetry,
  onApprove,
  showSourcesTip,
  onSourcesTipSeen,
  onSourcesTipSkipped,
  publicDemo
}: {
  turn: ChatTurn;
  turnNumber: number;
  copied: boolean;
  onCopy: () => void;
  onRetry: () => void;
  onApprove: () => void;
  showSourcesTip: boolean;
  onSourcesTipSeen: () => void;
  onSourcesTipSkipped: () => void;
  publicDemo: boolean;
}) {
  const headingId = `turn-${turn.id}-question`;
  const sourceScopeId = `turn-${turn.id}-sources`;
  const structureSources = turn.sources.filter(isPublicSource).filter((source) => source.kind === "book_structure");
  const sourceCount = publicDemo
    ? turn.sources.length
    : turn.displayGroups.reduce(
        (count, group) => count + group.source_numbers.length,
        0
      ) + structureSources.length;
  const facetSummary = answerFacetSummary(turn.facets);
  const modeSummary = archivistModeSummary(turn.archivistMode, turn.facets);
  const customMode = modeHasOverrides(turn.archivistMode, turn.facets);
  const progressiveHasClaims = turn.progressiveClaims.length > 0;
  const progressiveFinalizing = progressiveHasClaims
    && (turn.progressiveStage === "validating_answer" || turn.progressiveStage === "checking_release");
  const progressiveHeartbeatActive = (turn.progressiveHeartbeatCount ?? 0) > 0;
  const progressiveElapsed = formatProgressiveElapsed(
    turn.progressiveElapsedSeconds ?? 0
  );
  const progressiveClaimGroups = groupedProgressiveClaims(turn.progressiveClaims);
  const progressiveDisclosureId = `turn-${turn.id}-progressive-disclosure`;
  const fallbackNotice = authoredFallbackNotice(turn.answerStatus, turn.archivistMode);

  return (
    <article
      className={`conversation-turn is-${turn.status}`}
      id={`turn-${turn.id}`}
      aria-labelledby={headingId}
    >
      <div className="user-turn">
        <span>You</span>
        <h2 id={headingId}>{turn.question}</h2>
      </div>

      <div className="archivist-turn">
        <header className="archivist-turn-header">
          <div className="archivist-identity">
            <span><Library size={15} /></span>
            <div>
              <strong>Archivist</strong>
              <small className="sr-only">Turn {turnNumber}</small>
              <div className="turn-facet-summary">
                <span><i>Perspective</i>{modeSummary}</span>
                {customMode ? <span><i>Overrides</i>{facetSummary}</span> : null}
                {turn.requestedDelivery === "progressive" ? (
                  <span>
                    <i>Delivery</i>
                    {turn.responseDelivery === "progressive"
                      ? "Progressive · Experimental"
                      : "Complete · Fallback"}
                  </span>
                ) : null}
              </div>
            </div>
          </div>
        </header>

        {turn.status === "pending" && turn.responseDelivery === "complete" ? (
          <div className="archivist-thinking">
            {/* Within step 33: ProgressStatusIndicator is defined in frontend/src/shared/.
                These waiting labels advance on a timer, not on actual server stage messages. */}
            <ProgressStatusIndicator messages={QUESTION_STEPS} />
            <p>{turnNumber > 1 ? "Following the thread and preparing a response." : "Preparing the response that best fits your question."}</p>
          </div>
        ) : null}

        {turn.status === "pending" && turn.responseDelivery === "progressive" ? (
          <div className={`archivist-progressive${progressiveHasClaims ? " has-claims" : " is-preparing"}`}>
            <div
              className="progressive-live-stage"
              role="status"
              aria-live="polite"
              aria-atomic="true"
            >
              <Loader2 size={16} className="spin" aria-hidden="true" />
              <span className="progressive-stage-copy">
                <small>
                  {progressiveHasClaims
                    ? "Checked partial · Not final"
                    : "Answer in progress · Provisional"}
                </small>
                <strong>
                  {progressiveFinalizing
                    ? "Final checks are running; the displayed claims are not yet a complete answer."
                    : turn.progressiveMessage ?? "Connecting to Archivist…"}
                </strong>
              </span>
              <span
                className={`progressive-activity${progressiveHeartbeatActive ? " is-active" : ""}`}
              >
                <i aria-hidden="true" />
                {progressiveHeartbeatActive ? "Active" : "Working"} · {progressiveElapsed}
              </span>
            </div>
            {progressiveHasClaims ? (
              <div
                className="sr-only progressive-claim-announcements"
                role="log"
                aria-live="polite"
                aria-relevant="additions"
                aria-atomic="false"
              >
                {turn.progressiveClaims.map((claim) => (
                  <span key={claim.claimIndex}>
                    Checked manuscript claim {claim.claimIndex}: {claim.text}
                  </span>
                ))}
              </div>
            ) : null}
            <div
              className="progressive-answer-region"
              aria-label={progressiveHasClaims
                ? "Checked partial manuscript claims; answer still being assembled"
                : "Provisional answer preparation"}
              aria-describedby={progressiveDisclosureId}
              aria-busy="true"
            >
              {progressiveHasClaims ? (
                <div className="assistant-paper is-progressive">
                  <div className="progressive-response-badge">
                    <span>Checked partial</span>
                    <small>Not final</small>
                  </div>
                  <section className="output-block progressive-claims-block">
                    <div className="panel-title">
                      <h2>Checked manuscript claims</h2>
                      <BookOpen size={17} aria-hidden="true" />
                    </div>
                    <div className="answer-copy progressive-claims-copy" aria-live="off">
                      {progressiveClaimGroups.map((group) => (
                        <p key={group.paragraph}>
                          {group.claims.map((claim, index) => (
                            <span className="progressive-claim" key={claim.claimIndex}>
                              {index ? " " : null}
                              <span className="sr-only">Checked claim {claim.claimIndex}: </span>
                              <CitationText body={claim.text} sources={[]} />
                            </span>
                          ))}
                        </p>
                      ))}
                    </div>
                    <p className="progressive-claim-disclosure" id={progressiveDisclosureId}>
                      Each displayed claim passed its local evidence check, but this is only a partial
                      assembly. Final validation may still discard it; interpretive framing and sources
                      remain withheld until the complete answer is released.
                    </p>
                    <span className="progressive-caret" aria-hidden="true" />
                  </section>
                </div>
              ) : (
                <p className="progressive-waiting-copy" id={progressiveDisclosureId}>
                  Archivist is still preparing the answer. No answer text has been released. The
                  final answer will replace this status; direct-evidence turns may show checked
                  manuscript claims first.
                </p>
              )}
            </div>
          </div>
        ) : null}

        {turn.status === "error" ? (
          <div className="turn-error" role="alert">
            <AlertCircle size={18} />
            <div>
              <strong>
                {turn.budgetBlocked
                  ? "The local monthly cost limit stopped this request."
                  : turn.creditsExhausted
                    ? "Archivist is out of usage credits."
                    : turn.answerStatus === "generation_contract_failed"
                      ? "Archivist rejected an unverified response."
                      : "Archivist could not complete this answer."}
              </strong>
              <p>{turn.error}</p>
              {!publicDemo && (
                turn.validationErrorCode
                || turn.turnCostUsd !== undefined
                || turn.answerStrategyVersion
              ) ? (
                <details className="turn-error-details">
                  <summary>Technical details</summary>
                  {turn.answerStrategyVersion ? (
                    <span>Answer policy: <code>{turn.answerStrategyVersion}</code></span>
                  ) : null}
                  {turn.validationErrorCode ? (
                    <span>Validation code: <code>{turn.validationErrorCode}</code></span>
                  ) : null}
                  {turn.stageTimingsMs?.total !== undefined ? (
                    <span>Total time: {(turn.stageTimingsMs.total / 1000).toFixed(1)} seconds</span>
                  ) : null}
                  {turn.turnCostUsd !== undefined ? (
                    <span>Estimated API cost: {formatTurnCost(turn.turnCostUsd)}</span>
                  ) : null}
                </details>
              ) : null}
            </div>
            {turn.budgetBlocked && !publicDemo ? (
              <button type="button" onClick={onApprove}>
                <CircleDollarSign size={15} />
                Approve one request
              </button>
            ) : (
              <button type="button" onClick={onRetry}>
                <RotateCcw size={15} />
                {turn.answerStatus === "generation_contract_failed" ? "Retry request" : "Try again"}
              </button>
            )}
          </div>
        ) : null}

        {turn.status === "complete" ? (
          <div className="archivist-response">
            {fallbackNotice ? (
              <div
                className="turn-fallback-notice"
                role="status"
                aria-live="polite"
                aria-atomic="true"
              >
                <AlertCircle size={18} aria-hidden="true" />
                <div>
                  <strong>{fallbackNotice.heading}</strong>
                  <p>{fallbackNotice.message}</p>
                </div>
              </div>
            ) : (
              <span className="sr-only" role="status">Archivist's answer is ready.</span>
            )}
            <div className="assistant-paper">
              {/* Question trail, step 34 of 34 render: CitedTextPanel is defined in
                  frontend/src/sources/CitedTextPanel.tsx; it renders answer paragraphs/citations. */}
              <CitedTextPanel
                title="Archivist's answer"
                body={turn.answer}
                empty=""
                sources={turn.sources}
                sourceScopeId={sourceScopeId}
              />
            </div>
            <div className="archivist-response-footer">
              {sourceCount ? (
                <div className="turn-sources-onboarding">
                  {showSourcesTip ? (
                    <aside
                      className="sources-onboarding-tip"
                      aria-labelledby={`turn-${turn.id}-sources-tip-title`}
                    >
                      <div>
                        <span>How Archivist works</span>
                        <strong id={`turn-${turn.id}-sources-tip-title`}>
                          See what supports the answer
                        </strong>
                        <p>
                          Numbered citations open supporting passages. Expand Sources to inspect
                          the excerpts and manuscript locations yourself.
                        </p>
                      </div>
                      <div className="sources-onboarding-tip-actions">
                        <button type="button" onClick={onSourcesTipSeen}>Got it</button>
                        <button
                          type="button"
                          aria-label="Dismiss the Sources tip"
                          onClick={onSourcesTipSkipped}
                        >
                          <X size={15} aria-hidden="true" />
                        </button>
                      </div>
                    </aside>
                  ) : null}
                  <details
                    className="turn-sources-disclosure"
                    data-onboarding-target="sources"
                    onToggle={(event) => {
                      if (showSourcesTip && event.currentTarget.open) onSourcesTipSeen();
                    }}
                  >
                    <summary>
                      <span>
                        <BookOpen size={15} aria-hidden="true" />
                        <strong>Sources</strong>
                        <small>{sourceCount} {structureSources.length ? (sourceCount === 1 ? "reference" : "references") : (sourceCount === 1 ? "passage" : "passages")}</small>
                      </span>
                      <ChevronDown size={15} aria-hidden="true" />
                    </summary>
                    {/* Within step 34: PublicSourcesPanel and GroupedSourcesPanel are defined
                        in frontend/src/sources/. The reader can expand this Sources disclosure. */}
                    {publicDemo ? (
                      <PublicSourcesPanel
                        sources={turn.sources.filter(isPublicSource)}
                        sourceScopeId={sourceScopeId}
                      />
                    ) : (
                      <>
                        {turn.displayGroups.length > 0 && (
                          <GroupedSourcesPanel
                            title="Manuscript sources"
                            groups={turn.displayGroups}
                            sourceScopeId={sourceScopeId}
                          />
                        )}
                        {structureSources.length > 0 && (
                          <PublicSourcesPanel sources={structureSources} sourceScopeId={sourceScopeId} />
                        )}
                      </>
                    )}
                  </details>
                </div>
              ) : null}
              <div className="turn-response-actions">
                {!publicDemo && turn.answerStrategyVersion ? (
                  <span className="turn-strategy-chip">
                    {answerPolicyLabel(turn.answerStrategyVersion)}
                  </span>
                ) : null}
                {turn.answerStrategy === "full_context" ? (
                  <span className="turn-strategy-chip">Full book</span>
                ) : null}
                {!publicDemo && turn.turnCostUsd !== undefined ? (
                  <span className="turn-cost-chip">Est. {formatTurnCost(turn.turnCostUsd)}</span>
                ) : null}
                <button
                  type="button"
                  className="copy-answer-button"
                  aria-label={copied ? "Answer copied" : "Copy answer"}
                  title={copied ? "Answer copied" : "Copy answer"}
                  onClick={onCopy}
                >
                  {copied
                    ? <CheckCircle2 size={15} aria-hidden="true" />
                    : <Copy size={15} aria-hidden="true" />}
                  {copied ? "Copied" : "Copy"}
                </button>
              </div>
            </div>
          </div>
        ) : null}
      </div>
    </article>
  );
}
