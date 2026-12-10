/**
 * Plain language: Display the question box and, during a conversation, the settings for future
 * answers and the visual theme.
 *
 * Technical role: Render the controlled question field and submit controls, delegate
 * Settings presentation to ConversationSettingsPanel, and close its disclosure on submit.
 * Forward input/submit callbacks; answer requests remain in useConversation.
 */

import type { AnswerFacets, AnswerStrategy, ArchivistModeId, Project } from "../../api/client";
import type { ThemeId } from "../../appearance/themes";
import { ConversationSettingsPanel } from "./ConversationSettingsPanel";
import type { ResponseDelivery } from "../behavior/answerDelivery";
import { Loader2, Send } from "lucide-react";
import { useRef } from "react";
import type { FormEvent, RefObject } from "react";

export function ConversationComposer({
  maxQuestionLength = 4_000,
  location,
  project,
  question,
  archivistModeId,
  appearance,
  facets,
  answerStrategy,
  fullContextAvailable,
  responseDelivery,
  progressiveAvailable,
  pending,
  inputRef,
  onQuestionChange,
  onModeChange,
  onFacetsChange,
  onAppearanceChange,
  onResetModeDefaults,
  onAnswerStrategyChange,
  onResponseDeliveryChange,
  onOpenOnboarding,
  onSubmit
}: {
  maxQuestionLength?: number;
  location: "landing" | "thread";
  project: Project;
  question: string;
  archivistModeId: ArchivistModeId;
  appearance: ThemeId;
  facets: AnswerFacets;
  answerStrategy: AnswerStrategy;
  fullContextAvailable: boolean;
  responseDelivery: ResponseDelivery;
  progressiveAvailable: boolean;
  pending: boolean;
  inputRef?: RefObject<HTMLTextAreaElement>;
  onQuestionChange: (question: string) => void;
  onModeChange: (mode: ArchivistModeId) => void;
  onFacetsChange: (facets: AnswerFacets) => void;
  onAppearanceChange: (appearance: ThemeId) => void;
  onResetModeDefaults: () => void;
  onAnswerStrategyChange: (strategy: AnswerStrategy) => void;
  onResponseDeliveryChange: (delivery: ResponseDelivery) => void;
  onOpenOnboarding: (invoker: HTMLElement) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
}) {
  const settingsDisclosureRef = useRef<HTMLDetailsElement>(null);
  // The opening screen is one question box. Settings, including the advanced
  // perspective chooser, join the composer once a conversation exists.
  const showAnswerControls = location === "thread";
  const questionId = `archivist-question-${location}`;
  const groundingId = `question-grounding-note-${location}`;

  return (
    <form
      className={`chat-composer ${location === "thread" ? "is-docked" : "is-landing"}`}
      data-onboarding-target="ask"
      aria-label={`Ask a question about ${project.name}`}
      aria-busy={pending}
      onSubmit={(event) => {
        // Question trail, step 1 of 34: Ask/Send and the Enter shortcut reach this form handler.
        // Close the settings, then pass the form event to the callback supplied by the screen.
        if (settingsDisclosureRef.current) settingsDisclosureRef.current.open = false;
        // Question trail, step 2 of 34 call: onSubmit invokes handleFormSubmit, defined in
        // frontend/src/conversation/ConversationScreen.tsx.
        onSubmit(event);
      }}
    >
      <label className="chat-question-field" htmlFor={questionId}>
        <span>{location === "landing" ? "Begin the conversation" : "Your next question"}</span>
        <textarea
          ref={inputRef}
          id={questionId}
          rows={location === "landing" ? 2 : 1}
          required
          maxLength={maxQuestionLength}
          aria-describedby={groundingId}
          value={question}
          onChange={(event) => onQuestionChange(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              if (!pending && question.trim()) event.currentTarget.form?.requestSubmit();
            }
          }}
          placeholder={location === "landing"
            ? "What would you like to know about Cradle of the Empire?"
            : "Ask a follow-up question..."}
        />
      </label>

      <div className="chat-composer-options">
        {showAnswerControls ? (
          <ConversationSettingsPanel
            settingsDisclosureRef={settingsDisclosureRef}
            location={location}
            archivistModeId={archivistModeId}
            appearance={appearance}
            facets={facets}
            answerStrategy={answerStrategy}
            fullContextAvailable={fullContextAvailable}
            responseDelivery={responseDelivery}
            progressiveAvailable={progressiveAvailable}
            pending={pending}
            onModeChange={onModeChange}
            onFacetsChange={onFacetsChange}
            onAppearanceChange={onAppearanceChange}
            onResetModeDefaults={onResetModeDefaults}
            onAnswerStrategyChange={onAnswerStrategyChange}
            onResponseDeliveryChange={onResponseDeliveryChange}
            onOpenOnboarding={onOpenOnboarding}
          />
        ) : null}

        <div className="chat-composer-submit">
          <span id={groundingId}>
            <i aria-hidden="true" />
            {pending
              ? answerStrategy === "full_context"
                ? "Reading the full manuscript — this takes noticeably longer"
                : "You can draft the next question while Archivist works"
              : `${project.stats.searchable_chunks.toLocaleString()} searchable manuscript passages`}
          </span>
          <button type="submit" disabled={pending || !question.trim()}>
            {pending ? <Loader2 size={17} className="spin" /> : <Send size={16} />}
            <span>{pending ? "Working" : location === "landing" ? "Ask" : "Send"}</span>
          </button>
        </div>
      </div>
      <small className="composer-key-hint">Enter to send · Shift + Enter for a new line</small>
    </form>
  );
}
