/**
 * Plain language: Offer starter questions and a short guide to help a reader decide what to ask.
 *
 * Technical role: Keep the existing question templates and guide/focus state together. Call
 * parent callbacks to submit a starter or prepare editable question text.
 */

import openingQuestions from "../openingQuestions.json";
import { ArrowLeft, Library, MessageCircle, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

type GuidedStartIntent = "person" | "event" | "theme" | "passage";

type OpeningQuestion = {
  label: string;
  question: string;
};

type GuidedStartChoice = {
  label: string;
  description: string;
  template: string;
};

type GuidedStartRoute = {
  label: string;
  description: string;
  followUp: string;
  choices: ReadonlyArray<GuidedStartChoice>;
};

const OPENING_QUESTIONS: ReadonlyArray<OpeningQuestion> = openingQuestions;

const GUIDED_START_ROUTES: Record<GuidedStartIntent, GuidedStartRoute> = {
  person: {
    label: "A person",
    description: "Understand someone’s role, choices, or place in the larger story.",
    followUp: "What would you like to understand about this person?",
    choices: [
      {
        label: "A concise account",
        description: "Start with who they were and what they did.",
        template: "Who was [person], and what did they do?"
      },
      {
        label: "Why they matter",
        description: "Connect their actions to the manuscript’s larger story.",
        template: "Why does [person] matter to the manuscript's larger argument?"
      },
      {
        label: "How the book portrays them",
        description: "Examine the manuscript’s interpretation and evidence.",
        template: "How does the manuscript portray [person], and what evidence supports that portrayal?"
      }
    ]
  },
  event: {
    label: "An event or system",
    description: "Work out how something operated, happened, or changed.",
    followUp: "What kind of explanation would be most useful?",
    choices: [
      {
        label: "How it worked",
        description: "Get a direct explanation of the mechanics.",
        template: "How did [event or system] work?"
      },
      {
        label: "Causes and consequences",
        description: "Follow what produced it and what followed.",
        template: "How does the manuscript explain the causes and consequences of [event or system]?"
      },
      {
        label: "Why it matters",
        description: "Place it in the book’s larger historical argument.",
        template: "Why does [event or system] matter to the book's larger story?"
      }
    ]
  },
  theme: {
    label: "An argument or theme",
    description: "Follow an idea, tension, or claim through the manuscript.",
    followUp: "How would you like to follow this idea?",
    choices: [
      {
        label: "Clarify the idea",
        description: "Begin with what the manuscript means by it.",
        template: "What does the manuscript mean by [idea or theme]?"
      },
      {
        label: "Trace it through the book",
        description: "Connect evidence from more than one part of the story.",
        template: "How does the manuscript develop [idea or theme] across the book?"
      },
      {
        label: "Look for change over time",
        description: "Compare how the idea appears in different periods.",
        template: "How does [idea or theme] change between different periods in the manuscript?"
      }
    ]
  },
  passage: {
    label: "A passage or topic",
    description: "Find where the book discusses something and what it says.",
    followUp: "What should Archivist do with this topic?",
    choices: [
      {
        label: "Locate and explain it",
        description: "Find the relevant passages and summarize them.",
        template: "Where does the manuscript discuss [topic], and what does it say there?"
      },
      {
        label: "Synthesize its claims",
        description: "Bring the manuscript’s main points together.",
        template: "What are the manuscript's main claims about [topic]?"
      },
      {
        label: "Add historical context",
        description: "Connect the topic to the wider story told by the book.",
        template: "How does the manuscript place [topic] in its wider historical context?"
      }
    ]
  }
};

export function ConversationStarterPanel({
  onSubmitQuestion,
  onPrepareQuestion,
  onFocusQuestion
}: {
  onSubmitQuestion: (question: string) => void;
  onPrepareQuestion: (question: string, selectPlaceholder?: boolean) => void;
  onFocusQuestion: () => void;
}) {
  const [open, setOpen] = useState(false);
  const [intent, setIntent] = useState<GuidedStartIntent | null>(null);
  const guideTriggerRef = useRef<HTMLButtonElement>(null);
  const guideQuestionRef = useRef<HTMLHeadingElement>(null);
  const route = intent ? GUIDED_START_ROUTES[intent] : null;

  useEffect(() => {
    if (!open) return;
    window.requestAnimationFrame(() => guideQuestionRef.current?.focus({ preventScroll: true }));
  }, [intent, open]);

  function closeGuide(focusTrigger = true) {
    setOpen(false);
    setIntent(null);
    if (focusTrigger) {
      window.requestAnimationFrame(() => guideTriggerRef.current?.focus({ preventScroll: true }));
    }
  }

  if (open) {
    return (
      <section className="guided-start" aria-labelledby="guided-start-question">
        <header className="guided-start-header">
          <div className="guided-start-identity">
            <span><Library size={15} aria-hidden="true" /></span>
            <div>
              <strong>Archivist</strong>
              <small>Let’s shape a useful first question</small>
            </div>
          </div>
          <button type="button" aria-label="Close guided start" onClick={() => closeGuide()}>
            <X size={16} aria-hidden="true" />
          </button>
        </header>

        {route ? (
          <div className="guided-start-step">
            <button
              type="button"
              className="guided-start-back"
              onClick={() => setIntent(null)}
            >
              <ArrowLeft size={14} aria-hidden="true" />
              Back
            </button>
            <p>You chose {route.label.toLowerCase()}</p>
            <h2 id="guided-start-question" ref={guideQuestionRef} tabIndex={-1}>
              {route.followUp}
            </h2>
            <ul className="guided-start-options">
              {route.choices.map((choice) => (
                <li key={choice.label}>
                  <button
                    type="button"
                    onClick={() => {
                      closeGuide(false);
                      onPrepareQuestion(choice.template, true);
                    }}
                  >
                    <strong>{choice.label}</strong>
                    <span>{choice.description}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <div className="guided-start-step">
            <p>One quick question</p>
            <h2 id="guided-start-question" ref={guideQuestionRef} tabIndex={-1}>
              What are you hoping to explore?
            </h2>
            <ul className="guided-start-options is-intent-list">
              {(Object.entries(GUIDED_START_ROUTES) as Array<
                [GuidedStartIntent, GuidedStartRoute]
              >).map(([routeId, routeOption]) => (
                <li key={routeId}>
                  <button type="button" onClick={() => setIntent(routeId)}>
                    <strong>{routeOption.label}</strong>
                    <span>{routeOption.description}</span>
                  </button>
                </li>
              ))}
            </ul>
            <button
              type="button"
              className="guided-start-direct"
              onClick={() => {
                closeGuide(false);
                onFocusQuestion();
              }}
            >
              I already have a question
            </button>
          </div>
        )}
      </section>
    );
  }

  return (
    <section className="opening-suggestions" aria-labelledby="opening-suggestions-title">
      <p id="opening-suggestions-title">Or start here</p>
      <div>
        {OPENING_QUESTIONS.map((starter) => (
          <button
            type="button"
            key={starter.label}
            onClick={() => onSubmitQuestion(starter.question)}
          >
            <span>{starter.label}</span>
            <strong>{starter.question}</strong>
          </button>
        ))}
      </div>
      <button
        ref={guideTriggerRef}
        type="button"
        className="opening-guide-trigger"
        onClick={() => setOpen(true)}
      >
        <MessageCircle size={14} aria-hidden="true" />
        Help me choose a question
      </button>
    </section>
  );
}
