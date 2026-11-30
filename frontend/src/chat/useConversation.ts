/**
 * Plain language: Remember the conversation and take each question from waiting
 * to an answer or an error. Retrying keeps that turn's original choices and history.
 *
 * Technical role: Own the draft, ChatTurn list, conversation ID, and complete or
 * progressive request lifecycle. Preserve snapshots, history limits, fallback,
 * and error handling; notify the page about scrolling and cost updates through
 * callbacks. Page controls, confirmation dialogs, and rendering stay in ConversationScreen.
 */
import { useState } from "react";
import {
  ApiRequestError,
  DEFAULT_ANSWER_STRATEGY,
  PROVIDER_CREDITS_EXHAUSTED,
  ProgressiveStreamError,
  requestAnswer,
  streamAnswer,
  isProgressiveFallbackEligible,
  isProviderCreditsExhausted
} from "../api/client";
import type {
  AnswerFacets,
  AnswerStrategy,
  ArchivistModeId,
  ConversationHistoryTurn,
  CostSummary
} from "../api/client";
import type { Notice } from "../shared/NoticeBanner";
import { errorMessage } from "../shared/errors";
import {
  answerForConversationHistory,
  createConversationId,
  createTurnId,
  questionForConversationHistory
} from "./conversation";
import type { ChatTurn } from "./conversation";
import { DEFAULT_RESPONSE_DELIVERY, progressiveElapsedSeconds } from "./delivery";
import type { ResponseDelivery } from "./delivery";

type ConversationOptions = {
  projectId: string;
  publicDemo: boolean;
  progressiveAvailable: boolean;
  costLedgerAvailable: boolean;
  settings: {
    archivistModeId: ArchivistModeId;
    facets: AnswerFacets;
    answerStrategy: AnswerStrategy;
    responseDelivery: ResponseDelivery;
  };
  setNotice: (notice: Notice) => void;
  onTurnStarted: (turnId: string, firstTurn: boolean) => void;
  acceptCosts: (summary: CostSummary) => void;
  refreshCosts: () => Promise<void>;
};

export function useConversation({
  projectId,
  publicDemo,
  progressiveAvailable,
  costLedgerAvailable,
  settings: { archivistModeId, facets, answerStrategy, responseDelivery },
  setNotice,
  onTurnStarted,
  acceptCosts,
  refreshCosts
}: ConversationOptions) {
  const [question, setQuestion] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [conversationId, setConversationId] = useState(createConversationId);
  const pending = turns.some((turn) => turn.status === "pending");

  async function runTurn(
    turnId: string,
    turnQuestion: string,
    turnMode: ArchivistModeId,
    turnFacets: AnswerFacets,
    history: ConversationHistoryTurn[],
    allowOverBudget = false,
    turnStrategy: AnswerStrategy = DEFAULT_ANSWER_STRATEGY,
    turnDelivery: ResponseDelivery = DEFAULT_RESPONSE_DELIVERY
  ) {
    try {
      const questionOptions = {
        conversationId,
        turnId,
        archivistMode: turnMode,
        allowOverBudget,
        publicDemo,
        answerStrategy: turnStrategy
      };
      let actualDelivery: ResponseDelivery = turnDelivery;
      let result;
      if (turnDelivery === "progressive" && progressiveAvailable) {
        const progressiveStartedAt = Date.now();
        const elapsedAtActivity = () => progressiveElapsedSeconds(
          progressiveStartedAt,
          Date.now()
        );
        setTurns((current) => current.map((turn) => turn.id === turnId ? {
          ...turn,
          progressiveElapsedSeconds: 0,
          progressiveHeartbeatCount: 0
        } : turn));
        try {
          result = await streamAnswer(
            projectId,
            turnQuestion,
            5,
            turnFacets,
            history.slice(-6),
            {
              ...questionOptions,
              onStage: ({ stage, message }) => {
                setTurns((current) => current.map((turn) => turn.id === turnId ? {
                  ...turn,
                  progressiveStage: stage,
                  progressiveMessage: message,
                  progressiveElapsedSeconds: Math.max(
                    turn.progressiveElapsedSeconds ?? 0,
                    elapsedAtActivity()
                  )
                } : turn));
              },
              onHeartbeat: ({ count }) => {
                setTurns((current) => current.map((turn) => turn.id === turnId ? {
                  ...turn,
                  progressiveElapsedSeconds: Math.max(
                    turn.progressiveElapsedSeconds ?? 0,
                    elapsedAtActivity()
                  ),
                  progressiveHeartbeatCount: count
                } : turn));
              },
              onCheckedClaim: (claim) => {
                setTurns((current) => current.map((turn) => turn.id === turnId ? {
                  ...turn,
                  progressiveClaims: [...turn.progressiveClaims, claim],
                  progressiveElapsedSeconds: Math.max(
                    turn.progressiveElapsedSeconds ?? 0,
                    elapsedAtActivity()
                  )
                } : turn));
              }
            }
          );
        } catch (progressiveError) {
          if (!isProgressiveFallbackEligible(progressiveError)) throw progressiveError;
          actualDelivery = "complete";
          setTurns((current) => current.map((turn) => turn.id === turnId ? {
            ...turn,
            responseDelivery: "complete",
            answer: "",
            progressiveClaims: [],
            progressiveStage: undefined,
            progressiveMessage: undefined,
            progressiveElapsedSeconds: undefined,
            progressiveHeartbeatCount: undefined
          } : turn));
          setNotice({
            type: "info",
            text: "Progressive delivery is unavailable, so Archivist is returning a complete answer."
          });
          result = await requestAnswer(
            projectId,
            turnQuestion,
            5,
            turnFacets,
            history.slice(-6),
            questionOptions
          );
        }
      } else {
        actualDelivery = "complete";
        result = await requestAnswer(
          projectId,
          turnQuestion,
          5,
          turnFacets,
          history.slice(-6),
          questionOptions
        );
      }
      if (result.costs) acceptCosts(result.costs);
      else if (costLedgerAvailable) void refreshCosts();
      const validationFailed = result.answer_status === "generation_contract_failed";
      const creditsExhausted = result.answer_status === PROVIDER_CREDITS_EXHAUSTED;
      const pipelineFailed = validationFailed
        || creditsExhausted
        || result.answer_status === "corpus_integrity_failed";
      setTurns((current) => current.map((turn) => turn.id === turnId ? {
        ...turn,
        status: pipelineFailed ? "error" : "complete",
        answer: pipelineFailed ? "" : result.answer,
        answerStatus: result.answer_status,
        answerStrategy: result.answer_strategy ?? DEFAULT_ANSWER_STRATEGY,
        answerStrategyVersion: result.answer_strategy_version
          ?? result.run_diagnostics?.cohort.answer_strategy_version
          ?? undefined,
        responseDelivery: actualDelivery,
        resolvedQuery: result.resolved_query,
        archivistMode: result.archivist_mode ?? turnMode,
        facets: {
          historiographicalLens: result.historiographical_lens,
          voice: result.voice,
          worldview: result.worldview
        },
        sources: result.sources,
        displayGroups: result.display_groups ?? [],
        error: validationFailed
          ? "Relevant passages were found, but the generated response did not pass Archivist's evidence checks. No answer was presented as manuscript-grounded."
          : pipelineFailed
            ? result.answer
            : undefined,
        validationErrorCode: result.run_diagnostics?.validation_error_code ?? undefined,
        stageTimingsMs: result.run_diagnostics?.stage_timings_ms,
        progressiveClaims: [],
        progressiveStage: undefined,
        progressiveMessage: undefined,
        progressiveElapsedSeconds: undefined,
        progressiveHeartbeatCount: undefined,
        budgetBlocked: false,
        creditsExhausted,
        turnCostUsd: result.costs?.turn_usd ?? result.turn_cost_usd ?? undefined
      } : turn));
    } catch (error) {
      const budgetBlocked = (error instanceof ApiRequestError && error.status === 402)
        || (error instanceof ProgressiveStreamError && error.code === "cost_limit_exceeded");
      setTurns((current) => current.map((turn) => turn.id === turnId ? {
        ...turn,
        status: "error",
        answer: "",
        progressiveClaims: [],
        error: errorMessage(error),
        budgetBlocked,
        creditsExhausted: isProviderCreditsExhausted(error),
        progressiveStage: undefined,
        progressiveMessage: undefined,
        progressiveElapsedSeconds: undefined,
        progressiveHeartbeatCount: undefined
      } : turn));
      // A later call in the turn can fail after an earlier paid call succeeded.
      // Refresh on every failure so the ledger never looks artificially stale.
      if (costLedgerAvailable) void refreshCosts();
    }
  }

  // Shared by the composer and the opening starter questions, which send on one
  // click instead of filling the field and waiting for Ask.
  async function submitQuestion(rawQuestion: string) {
    const trimmedQuestion = rawQuestion.trim();
    if (!trimmedQuestion || pending) return;

    const history = turns
      .filter((turn) => turn.status === "complete")
      .slice(-6)
      .map((turn) => ({
        question: questionForConversationHistory(turn).slice(0, 4_000),
        answer: answerForConversationHistory(turn).slice(0, 12_000),
        archivist_mode: turn.archivistMode
      }));
    const turnId = createTurnId();
    const firstTurn = turns.length === 0;
    const nextTurn: ChatTurn = {
      id: turnId,
      question: trimmedQuestion,
      archivistMode: archivistModeId,
      facets: { ...facets },
      requestedStrategy: answerStrategy,
      requestedDelivery: responseDelivery,
      responseDelivery,
      status: "pending",
      answer: "",
      progressiveElapsedSeconds: responseDelivery === "progressive" ? 0 : undefined,
      progressiveHeartbeatCount: responseDelivery === "progressive" ? 0 : undefined,
      progressiveClaims: [],
      sources: [],
      displayGroups: [],
      budgetBlocked: false,
      creditsExhausted: false
    };

    setTurns((current) => [...current, nextTurn]);
    setQuestion("");
    onTurnStarted(turnId, firstTurn);
    await runTurn(
      turnId,
      trimmedQuestion,
      archivistModeId,
      facets,
      history,
      false,
      answerStrategy,
      responseDelivery
    );
  }

  async function retryTurn(turnId: string, allowOverBudget = false) {
    if (pending) return;
    const turnIndex = turns.findIndex((turn) => turn.id === turnId);
    const turn = turns[turnIndex];
    if (!turn) return;
    const history = turns
      .slice(0, turnIndex)
      .filter((candidate) => candidate.status === "complete")
      .slice(-6)
      .map((candidate) => ({
        question: questionForConversationHistory(candidate).slice(0, 4_000),
        answer: answerForConversationHistory(candidate).slice(0, 12_000),
        archivist_mode: candidate.archivistMode
      }));

    setTurns((current) => current.map((candidate) => candidate.id === turnId ? {
      ...candidate,
      status: "pending",
      answer: "",
      progressiveClaims: [],
      responseDelivery: candidate.requestedDelivery,
      error: undefined,
      answerStatus: undefined,
      validationErrorCode: undefined,
      answerStrategyVersion: undefined,
      stageTimingsMs: undefined,
      budgetBlocked: false,
      creditsExhausted: false,
      progressiveStage: undefined,
      progressiveMessage: undefined,
      progressiveElapsedSeconds: candidate.requestedDelivery === "progressive" ? 0 : undefined,
      progressiveHeartbeatCount: candidate.requestedDelivery === "progressive" ? 0 : undefined
    } : candidate));
    onTurnStarted(turnId, false);
    await runTurn(
      turnId,
      turn.question,
      turn.archivistMode,
      turn.facets,
      history,
      allowOverBudget,
      turn.requestedStrategy ?? DEFAULT_ANSWER_STRATEGY,
      turn.requestedDelivery
    );
  }

  // The page also resets its settings overrides, copied-answer indicator, costs,
  // and focus. Keep this operation limited to the conversation's own state.
  function resetConversation() {
    if (pending) return;
    setTurns([]);
    setQuestion("");
    setConversationId(createConversationId());
  }

  return {
    question,
    setQuestion,
    turns,
    conversationId,
    pending,
    submitQuestion,
    retryTurn,
    resetConversation
  };
}
