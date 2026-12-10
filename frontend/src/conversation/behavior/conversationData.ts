/**
 * Plain language: Describe what the browser remembers about each question and prepare completed
 * turns for use as conversation history. These are browser records, not database access.
 *
 * Technical role: Define ChatTurn, retain the existing interpretive-text/history rules, and
 * generate client IDs. These helpers do not call the backend or mutate turns.
 */

import type {
  AnswerFacets,
  AnswerStrategy,
  ArchivistModeId,
  ConversationHistoryTurn,
  DisplayGroup,
  ProgressiveAnswerStage,
  ProgressiveCheckedClaim,
  SourceReference
} from "../../api/client";
import { hasInterpretiveFrame } from "../../modes/answerFacets";
import type { ResponseDelivery } from "./answerDelivery";

type ChatTurnStatus = "pending" | "complete" | "error";

export type ChatTurn = {
  id: string;
  question: string;
  archivistMode: ArchivistModeId;
  facets: AnswerFacets;
  // What was requested, and what the server reports actually ran. They differ if
  // a request is rejected, so the badge reads the second one.
  requestedStrategy: AnswerStrategy;
  answerStrategy?: AnswerStrategy;
  answerStrategyVersion?: string;
  requestedDelivery: ResponseDelivery;
  // Capture the request context once. Retrying another turn must not change it.
  requestHistory: ConversationHistoryTurn[];
  responseDelivery: ResponseDelivery;
  status: ChatTurnStatus;
  answer: string;
  progressiveStage?: ProgressiveAnswerStage;
  progressiveMessage?: string;
  progressiveElapsedSeconds?: number;
  progressiveHeartbeatCount?: number;
  progressiveClaims: ProgressiveCheckedClaim[];
  answerStatus?: string;
  resolvedQuery?: string;
  sources: SourceReference[];
  displayGroups: DisplayGroup[];
  error?: string;
  validationErrorCode?: string;
  stageTimingsMs?: Record<string, number>;
  budgetBlocked?: boolean;
  creditsExhausted?: boolean;
  turnCostUsd?: number;
};

function splitInterpretiveAnswer(turn: ChatTurn) {
  const framed = turn.answerStatus === "answered"
    && hasInterpretiveFrame(turn.facets);
  const paragraphs = turn.answer.split(/\n{2,}/);
  if (!framed || paragraphs.length < 3) return null;
  return {
    preface: paragraphs[0],
    evidence: paragraphs.slice(1, -1).join("\n\n"),
    coda: paragraphs[paragraphs.length - 1]
  };
}

export function answerForConversationHistory(turn: ChatTurn) {
  return splitInterpretiveAnswer(turn)?.evidence ?? turn.answer;
}

export function questionForConversationHistory(turn: ChatTurn) {
  return turn.resolvedQuery?.trim() || turn.question;
}

function createClientId(prefix: "turn" | "conversation") {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2)}`;
}

export function createTurnId() {
  return createClientId("turn");
}

export function createConversationId() {
  return createClientId("conversation");
}
