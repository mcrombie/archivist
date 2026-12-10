/**
 * Plain language: Run the conversation: accept questions, remember the thread, show responses,
 * and connect settings, costs, and the optional product tour.
 *
 * Technical role: Assemble components/ using behavior/useConversation for requests,
 * useAnswerSettings for future-answer choices, and useOnboarding for tour progress.
 * Own page refs, theme, cost presentation, clipboard/confirmation actions, and the
 * coordination between those features; handleFormSubmit passes the draft to the conversation hook.
 */

import type { AppConfig, Project } from "../api/client";
import { questionCharacterLimit } from "../api/client";
import { DEFAULT_THEME } from "../appearance/themes";
import type { ThemeId } from "../appearance/themes";
import coverArt from "../assets/cradle-of-the-empire-cover.jpg";
import { ConversationCostButton } from "../costs/ConversationCostButton";
import { ConversationCostSheet } from "../costs/ConversationCostSheet";
import { CostLedgerDrawer } from "../costs/CostLedgerDrawer";
import { CostMeterButton } from "../costs/CostMeterButton";
import { createCostSummaryController } from "../costs/costSummary";
import type { CostSummaryState } from "../costs/costSummary";
import { modeHasOverrides } from "../modes/modes";
import { OnboardingTour } from "../onboarding/OnboardingTour";
import { useOnboarding } from "../onboarding/useOnboarding";
import { errorMessage } from "../shared/errors";
import type { Notice } from "../shared/NoticeBanner";
import type { ChatTurn } from "./behavior/conversationData";
import { ConversationComposer } from "./components/ConversationComposer";
import { ConversationTurnCard } from "./components/ConversationTurnCard";
import { NewConversationButton } from "./components/NewConversationButton";
import { ActiveConversationBanner } from "./components/ActiveConversationBanner";
import { ConversationStarterPanel } from "./components/ConversationStarterPanel";
import { useAnswerSettings } from "./behavior/useAnswerSettings";
import { useConversation } from "./behavior/useConversation";
import { CircleHelp, Library } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

export function ConversationScreen({
  config,
  project,
  setNotice
}: {
  config: AppConfig;
  project: Project;
  setNotice: (notice: Notice) => void;
}) {
  const publicDemo = config.exposure_profile === "public_demo";
  const fullContextAvailable = config.features.full_context_answers === true;
  const progressiveAvailable = config.features.progressive_answers === true;
  const {
    archivistModeId,
    facets,
    setFacets,
    answerStrategy,
    setAnswerStrategy,
    responseDelivery,
    changeArchivistMode,
    changeResponseDelivery,
    resetModeOverrides
  } = useAnswerSettings(progressiveAvailable);
  // The visual theme is its own setting, independent of the perspective.
  const [appearance, setAppearance] = useState<ThemeId>(DEFAULT_THEME);
  const [copiedTurnId, setCopiedTurnId] = useState<string | null>(null);
  const [costSummaryState, setCostSummaryState] = useState<CostSummaryState>({
    summary: null,
    loading: config.features.cost_ledger,
    error: null
  });
  const [costSummaryController] = useState(() => createCostSummaryController(setCostSummaryState));
  const { summary: costSummary, loading: costSummaryLoading } = costSummaryState;
  const costSummaryError = costSummaryState.error === null ? null : errorMessage(costSummaryState.error);
  const [costDrawerOpen, setCostDrawerOpen] = useState(false);
  const {
    onboardingOpen,
    onboardingReplay,
    onboardingInvokerRef,
    startOnboardingReplay,
    completeOnboardingTour,
    skipOnboardingTour,
    markOnboardingSourcesTipSeen,
    skipOnboardingSourcesTip,
    sourcesTipPending
  } = useOnboarding();
  const conversationRef = useRef<HTMLElement>(null);
  const landingQuestionRef = useRef<HTMLTextAreaElement>(null);
  const threadQuestionRef = useRef<HTMLTextAreaElement>(null);
  const refreshCostSummary = costSummaryController.refresh;
  const {
    question,
    setQuestion,
    turns,
    conversationId,
    pending,
    submitQuestion,
    retryTurn,
    resetConversation
  } = useConversation({
    projectId: project.id,
    publicDemo,
    progressiveAvailable,
    costLedgerAvailable: config.features.cost_ledger,
    settings: { archivistModeId, facets, answerStrategy, responseDelivery },
    setNotice,
    onTurnStarted: scrollToTurn,
    acceptCosts: costSummaryController.accept,
    refreshCosts: refreshCostSummary
  });
  const chatStarted = turns.length > 0;
  const customMode = modeHasOverrides(archivistModeId, facets);

  useEffect(() => {
    document.documentElement.dataset.vibe = appearance;
  }, [appearance]);

  useEffect(() => {
    if (!config.features.cost_ledger) {
      costSummaryController.clear();
      return;
    }
    void costSummaryController.activate(project.id, conversationId);
    return costSummaryController.dispose;
  }, [config.features.cost_ledger, conversationId, costSummaryController, project.id]);

  function scrollToTurn(turnId: string, firstTurn: boolean) {
    window.setTimeout(() => {
      const target = firstTurn
        ? conversationRef.current
        : document.getElementById(`turn-${turnId}`);
      if (!target) return;
      const behavior: ScrollBehavior = window.matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "auto"
        : "smooth";
      target.scrollIntoView({ behavior, block: "start" });
    }, 80);
  }

  // Question trail, step 2 of 34: Receive the form event from ConversationComposer.
  // Both question boxes below pass onSubmit={handleFormSubmit} as a callback.
  // ConversationComposer invokes it when React delivers the form's submit event.
  async function handleFormSubmit(event: FormEvent<HTMLFormElement>) {
    // Keep the browser's normal form submission from navigating away or reloading the page.
    event.preventDefault();
    // Question trail, step 3 of 34 call: submitQuestion is defined in
    // frontend/src/conversation/behavior/useConversation.ts. Pass the current question text.
    await submitQuestion(question);
  }

  async function approveTurn(turnId: string) {
    const approved = window.confirm(
      "Approve one Archivist request above the local monthly budget? This does not change your saved limit."
    );
    if (!approved) return;
    await retryTurn(turnId, true);
  }

  async function copyAnswer(turn: ChatTurn) {
    try {
      await navigator.clipboard.writeText(turn.answer);
      setCopiedTurnId(turn.id);
      window.setTimeout(() => setCopiedTurnId((current) => current === turn.id ? null : current), 1800);
    } catch {
      setNotice({ type: "error", text: "The answer could not be copied." });
    }
  }

  function startNewConversation() {
    if (pending) return;
    resetConversation();
    resetModeOverrides();
    setCopiedTurnId(null);
    costSummaryController.clear();
    const behavior: ScrollBehavior = window.matchMedia("(prefers-reduced-motion: reduce)").matches
      ? "auto"
      : "smooth";
    window.scrollTo({ top: 0, behavior });
    window.setTimeout(() => landingQuestionRef.current?.focus({ preventScroll: true }), 0);
  }

  function changeAppearance(nextAppearance: ThemeId) {
    setAppearance(nextAppearance);
  }

  function focusLandingQuestion(candidateQuestion = question, selectPlaceholder = false) {
    window.requestAnimationFrame(() => {
      const input = landingQuestionRef.current;
      if (!input) return;
      input.focus({ preventScroll: true });
      const placeholderStart = selectPlaceholder ? candidateQuestion.indexOf("[") : -1;
      const placeholderEnd = selectPlaceholder ? candidateQuestion.indexOf("]", placeholderStart) : -1;
      if (placeholderStart >= 0 && placeholderEnd > placeholderStart) {
        input.setSelectionRange(placeholderStart, placeholderEnd + 1);
      } else {
        input.setSelectionRange(candidateQuestion.length, candidateQuestion.length);
      }
      const bounds = input.getBoundingClientRect();
      if (bounds.top < 24 || bounds.bottom > window.innerHeight - 24) {
        const behavior: ScrollBehavior = window.matchMedia("(prefers-reduced-motion: reduce)").matches
          ? "auto"
          : "smooth";
        input.scrollIntoView({ behavior, block: "center" });
      }
    });
  }

  function prepareLandingQuestion(candidateQuestion: string, selectPlaceholder = false) {
    setQuestion(candidateQuestion);
    focusLandingQuestion(candidateQuestion, selectPlaceholder);
  }

  function openOnboardingReplay(invoker: HTMLElement) {
    setCostDrawerOpen(false);
    startOnboardingReplay(invoker);
  }

  function finishOnboardingFocus() {
    window.requestAnimationFrame(() => {
      const input = chatStarted ? threadQuestionRef.current : landingQuestionRef.current;
      if (!input) return;
      input.focus({ preventScroll: true });
      const bounds = input.getBoundingClientRect();
      if (bounds.top < 24 || bounds.bottom > window.innerHeight - 24) {
        input.scrollIntoView({
          behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
            ? "auto"
            : "smooth",
          block: "center"
        });
      }
    });
  }

  const sourcesTipTurnId = sourcesTipPending
    ? turns.find((turn) => turn.status === "complete" && turn.sources.length > 0)?.id ?? null
    : null;

  return (
    <section
      className={`chat-page${chatStarted ? " has-conversation" : ""}`}
      aria-labelledby="question-page-title"
    >
      <section className="chat-landing">
        <figure className="chat-cover-panel">
          <img
            src={coverArt}
            alt="Cover art for Cradle of the Empire: an ancient tree overlooking sailing ships"
            width="896"
            height="1344"
            decoding="async"
          />
          <span className="chat-cover-vignette" aria-hidden="true" />
          <figcaption>
            <span>Featured manuscript</span>
            <strong>{project.name}</strong>
          </figcaption>
        </figure>

        <div className="chat-intro-panel">
          <header className="chat-landing-header">
            <div className="chat-brand">
              <span><Library size={22} /></span>
              <strong>Archivist</strong>
              <i aria-hidden="true" />
              <small>An AI historian grounded in a single manuscript</small>
            </div>
            {!chatStarted ? (
              config.features.cost_ledger ? (
                <div className="chat-header-actions">
                  <CostMeterButton
                    summary={costSummary}
                    loading={costSummaryLoading}
                    open={costDrawerOpen}
                    onOpen={() => setCostDrawerOpen(true)}
                  />
                </div>
              ) : null
            ) : (
              <NewConversationButton pending={pending} onStart={startNewConversation} />
            )}
          </header>

          {!chatStarted ? (
            <div className="chat-start-hub">
              <div className="chat-intro-copy">
                <div className="chat-intro-lede">
                  <h1 id="question-page-title">Cradle of the Empire: A Big History of Virginia</h1>{" "}
                  <p>
                    traces the making of the American imperial system through Virginia—from the
                    tectonic collisions that raised the Appalachians to the empire of the present
                    day.
                  </p>
                </div>
                <p className="chat-intro-description">
                  Ask anything about the manuscript. Archivist searches this book—not the open
                  web—and cites the passages behind every answer.
                </p>
              </div>
              <ConversationComposer
                maxQuestionLength={questionCharacterLimit(publicDemo)}
                location="landing"
                project={project}
                question={question}
                archivistModeId={archivistModeId}
                appearance={appearance}
                facets={facets}
                answerStrategy={answerStrategy}
                fullContextAvailable={fullContextAvailable}
                responseDelivery={responseDelivery}
                progressiveAvailable={progressiveAvailable}
                pending={pending}
                inputRef={landingQuestionRef}
                onQuestionChange={setQuestion}
                onModeChange={changeArchivistMode}
                onFacetsChange={setFacets}
                onAppearanceChange={changeAppearance}
                onResetModeDefaults={resetModeOverrides}
                onAnswerStrategyChange={setAnswerStrategy}
                onResponseDeliveryChange={changeResponseDelivery}
                onOpenOnboarding={openOnboardingReplay}
                onSubmit={handleFormSubmit}
              />
              <ConversationStarterPanel
                onSubmitQuestion={submitQuestion}
                onPrepareQuestion={prepareLandingQuestion}
                onFocusQuestion={() => focusLandingQuestion()}
              />
              <div className="chat-evidence-caveat">
                <button
                  type="button"
                  onClick={(event) => openOnboardingReplay(event.currentTarget)}
                >
                  <CircleHelp size={14} aria-hidden="true" />
                  How Archivist works
                </button>
              </div>
            </div>
          ) : (
            <div className="chat-start-hub is-conversation-open">
              <ActiveConversationBanner projectName={project.name} />
            </div>
          )}
        </div>
      </section>

      {chatStarted ? (
        <section
          className="conversation-shell"
          id="conversation-thread-start"
          ref={conversationRef}
          aria-label="Conversation with Archivist"
        >
          <header className="conversation-header">
            <a className="conversation-brand" href="#question-page-title" aria-label="Return to the Archivist introduction">
              <span><Library size={18} /></span>
              <span>
                <strong>Archivist</strong>
                <small>{project.name}</small>
              </span>
            </a>
            <div className="conversation-actions">
              {config.features.cost_ledger ? (
                <CostMeterButton
                  summary={costSummary}
                  loading={costSummaryLoading}
                  open={costDrawerOpen}
                  onOpen={() => setCostDrawerOpen(true)}
                />
              ) : config.features.conversation_costs ? (
                <ConversationCostButton
                  turns={turns}
                  open={costDrawerOpen}
                  onOpen={() => setCostDrawerOpen(true)}
                />
              ) : null}
              <NewConversationButton pending={pending} onStart={startNewConversation} />
            </div>
          </header>

          <ol className="conversation-thread" aria-label="Conversation turns">
            {turns.map((turn, index) => (
              <li key={turn.id} className={`turn-list-item is-${turn.status}`}>
                {/* Question trail, step 33 of 34 render: ConversationTurnCard is defined in
                    frontend/src/conversation/components/ConversationTurnCard.tsx.
                    React renders updated turns; Python does not call this component. */}
                <ConversationTurnCard
                  turn={turn}
                  turnNumber={index + 1}
                  copied={copiedTurnId === turn.id}
                  onCopy={() => copyAnswer(turn)}
                  onRetry={() => retryTurn(turn.id)}
                  onApprove={() => approveTurn(turn.id)}
                  showSourcesTip={turn.id === sourcesTipTurnId}
                  onSourcesTipSeen={markOnboardingSourcesTipSeen}
                  onSourcesTipSkipped={skipOnboardingSourcesTip}
                  publicDemo={publicDemo}
                />
              </li>
            ))}
          </ol>

          <div className="conversation-composer-dock">
            <ConversationComposer
              maxQuestionLength={questionCharacterLimit(publicDemo)}
              location="thread"
              project={project}
              question={question}
              archivistModeId={archivistModeId}
              appearance={appearance}
              facets={facets}
              answerStrategy={answerStrategy}
              fullContextAvailable={fullContextAvailable}
              responseDelivery={responseDelivery}
              progressiveAvailable={progressiveAvailable}
              pending={pending}
              inputRef={threadQuestionRef}
              onQuestionChange={setQuestion}
              onModeChange={changeArchivistMode}
              onFacetsChange={setFacets}
              onAppearanceChange={changeAppearance}
              onResetModeDefaults={resetModeOverrides}
              onAnswerStrategyChange={setAnswerStrategy}
              onResponseDeliveryChange={changeResponseDelivery}
              onOpenOnboarding={openOnboardingReplay}
              onSubmit={handleFormSubmit}
            />
          </div>
        </section>
      ) : null}

      {config.features.cost_ledger ? (
        <CostLedgerDrawer
          open={costDrawerOpen}
          summary={costSummary}
          loading={costSummaryLoading}
          error={costSummaryError}
          turns={turns}
          onClose={() => setCostDrawerOpen(false)}
          onRefresh={refreshCostSummary}
        />
      ) : config.features.conversation_costs ? (
        <ConversationCostSheet
          open={costDrawerOpen}
          turns={turns}
          onClose={() => setCostDrawerOpen(false)}
        />
      ) : null}
      <OnboardingTour
        open={onboardingOpen}
        projectName={project.name}
        replay={onboardingReplay}
        replayInvoker={onboardingInvokerRef.current}
        onComplete={completeOnboardingTour}
        onSkip={skipOnboardingTour}
        onFinishFocus={finishOnboardingFocus}
      />
    </section>
  );
}
