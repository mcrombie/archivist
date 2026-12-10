# Finding your way around the React frontend

**Purpose:** Explain where the screen's pieces live and how they work together.
**Status:** Maintained guide to the checked-out source; it does not establish production state.

## Names tell you what kind of file you are opening

Use a UI role in a component name, with the same name for its `.tsx` file and export:

| Name ending | Meaning | Example |
| --- | --- | --- |
| `Screen` | A whole view that assembles the interface and connects its state | `ConversationScreen.tsx` |
| `Panel` | A section within a screen | `ConversationSettingsPanel.tsx`, `GroupedSourcesPanel.tsx` |
| `Card` | One item shown within a larger view | `ConversationTurnCard.tsx` |
| `Banner`, `Header`, `Indicator` | A notice, heading area, or status display | `ActiveConversationBanner.tsx`, `ArchiveToolHeader.tsx`, `ProgressStatusIndicator.tsx` |
| `Button`, `Select`, `Text`, `Tour` | A specific control or display | `NewConversationButton.tsx`, `FacetSelect.tsx`, `CitationText.tsx`, `OnboardingTour.tsx` |
| `Sheet`, `Drawer` | An overlay or sliding panel | `ConversationCostSheet.tsx`, `CostLedgerDrawer.tsx` |

Calling every component a screen would hide the distinction between a whole view and one of
its controls. `App.tsx` is the application root, and `main.tsx` mounts it; their conventional names
describe startup. Hooks such as `useConversation.ts` manage state and actions without rendering
their own HTML. Other `.ts` files, such as `api/client.ts`, `api/ndjson.ts`, and
`appearance/themes.ts`, describe their non-visual responsibility. Python backend modules use
service, HTTP, and data names rather than UI suffixes.

The earlier screens are `archive-tools/ArchiveSetupScreen.tsx`, `ArchiveToolsScreen.tsx`,
`BookIndexScreen.tsx`, and `ManuscriptReaderScreen.tsx`. Today's App does not mount them.
The folder name avoids confusing these source files with the ignored private `projects/` data
directory. Renaming them does not enable uploads or change the current navigation.

The main submission names distinguish three responsibilities:

```text
ConversationScreen.handleFormSubmit(event)   Handle the browser's form event
    → useConversation.submitQuestion(text)  Start a turn and manage its state
        → api/client.requestAnswer(...)     Send a complete-answer request
          or api/client.streamAnswer(...)  Receive progressive events and a final result
```

`onSubmit={handleFormSubmit}` passes a function to the form component. The form calls it later
with the event; writing a function name without parentheses does not invoke it during rendering.
Theme names now use `ThemeId`, `THEMES`, and `DEFAULT_THEME`. Existing theme IDs, saved values,
event strings, and the CSS `data-vibe` attribute retain their values.

## Start with the component that owns the work

A React component is a function that describes part of the interface. Giving it a file and a
name that describes its UI role makes it easier to find. Its filename matches the component
export; the naming pass preserves its rendered interface and data flow. Related state can live
in a custom hook, as the answer
settings, onboarding, and conversation requests now do. Small helpers used only by a component stay beside it.

Paths below start at `frontend/src/`:

| What you want to understand | File or directory | Responsibility |
| --- | --- | --- |
| Starting React | `main.tsx` | Load styles and mount App. |
| Opening the application | `App.tsx` | Fetch configuration, check manuscript readiness, and select the startup or conversation screen. |
| Assembling the conversation screen | `conversation/ConversationScreen.tsx` | Connect the hooks and views; coordinate form submission, page focus, theme, clipboard, confirmation, and cost displays. |
| Running questions and retries | `conversation/behavior/useConversation.ts` | Own the draft, turns, conversation ID, request snapshots, history, complete/progressive delivery, and failure handling. |
| Choosing future-answer settings | `conversation/behavior/useAnswerSettings.ts` | Keep perspective, overrides, answer strategy, delivery preference, and their reset rules together. |
| Typing and submitting | `conversation/components/ConversationComposer.tsx` | Render the controlled question box and submit button, close Settings on submit, and forward input/submission callbacks. |
| Displaying Settings | `conversation/components/ConversationSettingsPanel.tsx` | Render perspective, theme, available scope/delivery controls, and tour replay using supplied values and callbacks. |
| Reading one response | `conversation/components/ConversationTurnCard.tsx` | Render a pending, completed, or failed turn with its recorded options and source disclosures. |
| Starting a thread | `conversation/components/ConversationStarterPanel.tsx`, `conversation/components/NewConversationButton.tsx`, `conversation/components/ActiveConversationBanner.tsx` | Starter questions, guided question templates, and the existing new-thread controls. |
| What a turn remembers | `conversation/behavior/conversationData.ts` | The ChatTurn type, history preparation, and client ID helpers. |
| Perspective options | `modes/modes.ts`, `modes/answerFacets.ts`, `modes/FacetSelect.tsx` | Mode definitions, explanatory labels, and the existing option dropdown. |
| Cost displays | `costs/` | Buttons, dialogs, answer-by-answer costs, formatting, and the existing summary controller. |
| Answers and citations | `sources/` | Output paragraphs, citation buttons, public references, development passages, and source navigation. |
| Messages used by multiple screens | `shared/` | ProgressStatusIndicator, NoticeBanner and its Notice type, and error-message formatting. |
| Earlier project tools | `archive-tools/` | Preserved upload, tool-selection, manuscript-viewing, and indexing components. App does not currently mount these screens. |
| Remembering orientation progress | `onboarding/useOnboarding.ts` | Hold tour/replay state and source-tip actions; delegate saved progress to onboarding.ts. |
| Displaying the orientation | `onboarding/OnboardingTour.tsx` | Render tour steps and manage dialog focus and spotlight positioning. |
| HTTP communication | `api/client.ts` | Request/response types and the public/development request paths. |
| Decoding a progressive response | `api/ndjson.ts` | Buffer UTF-8 network chunks into JSON lines and deliver values in order; the client validates the message protocol. |
| Delivery preference and waiting labels | `conversation/behavior/answerDelivery.ts` | Remember Complete/Progressive where available and format elapsed time for the UI. |

## Inside the conversation feature

Start with `conversation/ConversationScreen.tsx`: it connects the visual pieces in
`components/` to the state and workflow in `behavior/`.

```text
conversation/
├── ConversationScreen.tsx
├── components/
│   ├── ActiveConversationBanner.tsx
│   ├── ConversationComposer.tsx
│   ├── ConversationSettingsPanel.tsx
│   ├── ConversationStarterPanel.tsx
│   ├── ConversationTurnCard.tsx
│   └── NewConversationButton.tsx
├── behavior/
│   ├── useConversation.ts
│   ├── useAnswerSettings.ts
│   ├── conversationData.ts
│   └── answerDelivery.ts
├── openingQuestions.json
└── conversation.css
```

The two `use...` files are React hooks that manage state and actions. `conversationData.ts`
defines the browser's turn records, prepares history, and creates identifiers; it does not
access a database. `answerDelivery.ts` remembers the Complete/Progressive preference and
formats waiting times. The HTTP requests themselves remain in `api/client.ts`.

Folders show responsibility, while the component diagram below shows rendering relationships.
For example, the composer renders the settings panel, but their files are siblings in
`components/`. Source, cost, and onboarding files remain in their own feature folders.
These folder names are a navigation convention, not a React requirement.

## How state reaches the screen

`ConversationScreen` calls `useConversation` to remember the draft and conversation turns. It passes
values down to `ConversationComposer` as **props**: inputs to the child component. It also passes
callbacks such as `onQuestionChange` and `onSubmit`, which let the child report what the user did.
The parent changes its state, and React renders the updated values.

```mermaid
flowchart TD
    App[App: startup and readiness] --> Q[ConversationScreen: page coordination]
    Q --> C[ConversationComposer: question form]
    C --> S[ConversationSettingsPanel: controls]
    Q --> T[ConversationTurnCard: one response]
    Q --> Costs[Cost views]
    Q --> Tour[OnboardingTour]
    C -->|input and submit callbacks| Q
    Q -->|state and request handlers| H[useConversation]
    H -->|requests| API[api/client.ts]
    T --> Sources[CitedTextPanel, CitationText, source views]
```

For Lesson 1, find `handleFormSubmit` in `ConversationScreen.tsx`. Follow its call to `submitQuestion` in
`useConversation.ts`, then to `runTurn` in that same hook. The composer receives `handleFormSubmit` through
its `onSubmit` prop. `runTurn` calls `api/client.ts`, which crosses the HTTP boundary. The hook
holds React state for this page instance; it is neither a separate server nor a global store.

## The first custom hook: answer settings

`ConversationScreen` calls `useAnswerSettings(progressiveAvailable)` during rendering. The hook groups
four related pieces of React state and returns their current values and the functions that change
them. It renders no HTML and sends no answer request. Its state still belongs to that instance of
ConversationScreen; another caller gets separate live state, not access to a global settings object.

The existing reset rules are deliberately different:

| Action | Result |
| --- | --- |
| Open a fresh visit | Start in Professional, with its default facets and retrieved-passage strategy. Restore a valid saved delivery preference only if progressive answers are available. |
| Choose a perspective | Replace custom facets with that perspective's defaults; retain strategy, delivery, and theme. |
| Reset overrides | Restore the currently selected perspective's facets; retain the perspective itself and other settings. |
| Start a new conversation | ConversationScreen clears the thread and calls the same override reset; the selected perspective, strategy, delivery, and theme remain. |
| Change delivery | Update the page and try to save the preference. If progressive delivery is unavailable, use complete delivery without overwriting the stored preference. |

The theme stays in ConversationScreen because appearance is independent of answer settings. A setting
change applies to future questions: submitted turns keep their own snapshots, including on retry.
The backend still decides which requests it accepts; organizing client state does not change
server-side feature or exposure enforcement.

Run `npm run test:settings` from `frontend/` to exercise these rules. The tests mount React in
jsdom, a simulated browser DOM, and interact with controls using synthetic, mocked API responses.
They also exercise hidden facet overrides through a small test component and simulate storage
failures. They do not call a real server or provider and do not establish visual layout in a browser.

## Settings presentation and Settings state

`ConversationSettingsPanel.tsx` describes the controls the reader sees. `useAnswerSettings.ts` remembers
answer choices and implements their reset/persistence rules. The theme remains in ConversationScreen.
These are separate responsibilities: a dropdown or radio button displays a supplied value and
reports a change through a callback; the state owner decides how that choice updates the app.

For example, choosing a perspective follows this path:

```text
ConversationSettingsPanel: onModeChange(mode.id)
    → callback passed through ConversationComposer from ConversationScreen
    → useAnswerSettings: changeArchivistMode
    → React renders the controls with the updated mode and facets
```

The composer still decides when Settings appears: only in a conversation, not on the opening
screen. It also retains the reference to the native `<details>` element and passes that reference
to ConversationSettingsPanel. Submitting closes that element before forwarding the form event. This
keeps form behavior beside the question input and makes the panel's markup easy to find.

The extracted component adds no wrapper element and keeps IDs, labels, classes, and feature gates.
While an answer is pending, perspective/scope/delivery controls stay disabled; theme and tour
controls remain usable. Fine-grained lens, voice, and worldview controls remain hidden behind
the existing constant in ConversationSettingsPanel.

The settings suite now has 12 tests, including three presentation checks that passed before and
after extraction: feature visibility and label targets, pending controls, and closing Settings
on submit while preserving Enter/Shift+Enter/input-composition behavior. A separate migration audit
compared 80 synthetic composer renderings and found identical HTML. Static markup and jsdom
checks do not establish real-browser layout or keyboard behavior across browsers.

## The second custom hook: onboarding

`ConversationScreen` calls `useOnboarding()` to remember whether the optional tour is open, which
control opened it, and whether the reader has acknowledged the Sources explanation. Like the
settings hook, it renders no HTML and sends no answer request. Its React state belongs to the
calling ConversationScreen instance; the existing browser storage helper supplies saved progress.

Three files have distinct jobs:

| File | What belongs there |
| --- | --- |
| `onboarding/useOnboarding.ts` | Open/close state, replay rules, the opener reference, and source-tip acknowledgements. |
| `onboarding/OnboardingTour.tsx` | Tour markup, step navigation, dialog focus, and spotlight positioning. |
| `onboarding/onboarding.ts` | Saved-data parsing, pure state transitions, and storage with a page-memory fallback. |

ConversationScreen keeps the small pieces that connect features: closing the cost panel before replay,
choosing the first completed answer with sources for the pending tip, and locating the page's
question box for the existing non-replay focus callback. The hook therefore needs no knowledge
of cost components or conversation turns.

Every current UI entry point opens a replay. Finishing, closing, or pressing Escape leaves saved
tour progress unchanged. Source-tip actions are separate: opening Sources or choosing **Got it**
saves `seen`; dismissing the tip saves `skipped`. Nothing opens automatically.

`npm run test:onboarding` includes eight React/jsdom interaction checks that passed before and
after extraction. They cover replay, focus restoration, cost-panel closure, source eligibility,
and saved acknowledgements. Simulated geometry and dialog methods check logic, not real-browser
layout or native focus trapping. See [Reader onboarding](reader_onboarding.md).

## The third custom hook: conversation requests

`useConversation` owns the draft question, turns, conversation ID, and the functions that submit
or retry a turn. Its `pending` value is derived from the turn list. A request snapshots the selected
perspective, facets, strategy, delivery, and request history so later changes do not rewrite it.

The main functions form a small execution trace:

1. `submitQuestion` trims the question, rejects empty/overlong input or a currently pending request,
   prepares history, adds a pending turn, clears the draft, and calls `runTurn`.
2. `runTurn` requests complete or progressive delivery and updates the same turn as activity,
   results, or errors arrive. Only unsupported progressive endpoints (404/405/501) permit the
   existing automatic complete-answer fallback; an interrupted stream does not trigger another request.
3. `retryTurn` reuses the turn ID, recorded options, and saved `requestHistory`. Repairing an earlier
   failed turn cannot change the original request's context. New questions use newly completed turns.
4. `resetConversation` clears the draft and turns and creates a new conversation ID when no turn
   is pending. ConversationScreen also resets facet overrides, copy feedback, and costs, then restores
   page position and focus. The selected perspective, strategy, delivery, and theme remain.

The hook receives callbacks for turn-start scrolling, notices, accepting cost summaries, and
refreshing costs. A **callback** lets it report an event without knowing how the page implements
the response. ConversationScreen still owns browser refs, the clipboard, the budget-confirmation dialog,
and the cost controller. The API client still owns HTTP serialization and stream validation.

History preparation retains up to six completed turns, prefers the resolved standalone question,
and removes interpretive framing where the existing history helper recognizes it. The API client
applies the public profile's narrower one-turn and character limits afterward. These frontend
choices do not replace the backend's validation or authorization.
The composer limits questions to 1,500 characters publicly and 4,000 in development. The submit
guard also checks programmatically supplied text and retains an overlong draft with a notice.
`retrieval_unavailable` becomes an error with a retry action, not a completed answer or history entry.

Run `npm run test:conversation` for the React/jsdom interaction checks. They cover
input limits, pending guards, history, retry snapshots, thread reset, budget confirmation,
rejected answers, credit errors, cost refreshes, progressive activity, fallback, and broken streams.
Responses and NDJSON streams are synthetic; no backend or provider is contacted. These checks
verify application logic, not deployed streaming or browser layout.

## Why feature folders?

Cost components live beside cost helpers, and citation components live beside source navigation.
This lets you explore one feature without searching a large miscellaneous components directory.
`shared/` is reserved for the few pieces used across features. Imports point directly to the file
that defines a component or helper, so the dependency is visible while reading the caller.

Shared data types use TypeScript's `import type`. For example, cost views can describe a
`ChatTurn` without loading the conversation screen. React component names use capital letters;
helper modules such as `conversationData.ts` and `costDisplay.ts` use descriptive lower-case names.

The public and development boundaries still belong to configuration and the backend. Keeping
an older tool in `archive-tools/` preserves its code; it does not enable that screen or expose a new
route. See the [system overview](system_overview.md) and [project map](project_structure.md).
