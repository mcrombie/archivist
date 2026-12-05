/**
 * Plain language: Check that changing answer settings affects future questions
 * while existing answers, retries, and the visual theme keep their own choices.
 * Also check which controls appear and how Settings behaves when a question is sent.
 *
 * Technical role: Mount real React components in jsdom, dispatch form/keyboard
 * events, and replace fetch with synthetic responses. No backend or provider is contacted.
 */
import assert from "node:assert/strict";
import { after, afterEach, before, test } from "node:test";
import { JSDOM } from "jsdom";
import { createServer } from "vite";

const DELIVERY_KEY = "archivist.answer-delivery.v1";
const PROFESSIONAL = {
  historiographicalLens: "evidence_first", voice: "plainspoken", worldview: "secular_humanist"
};
const POLLYANNA = {
  historiographicalLens: "triumphalist", voice: "plainspoken", worldview: "none"
};
const project = {
  id: "current", name: "Synthetic manuscript", created_at: "", updated_at: "",
  settings: { ignore_existing_index: true, consult_existing_index: false },
  source_files: [], ignored_documents: [], existing_index_documents: [],
  stats: { source_files: 1, chunks: 3, searchable_chunks: 3, existing_index_chunks: 0 },
  embedded: true, embedded_chunks: 3
};
let dom;
let server;
let React;
let act;
let createRoot;
let ConversationScreen;
let ConversationComposer;
let useAnswerSettings;
let root;
let host;
let requests;
let failNextRequest = false;
const originalFetch = globalThis.fetch;

before(async () => {
  dom = new JSDOM("<!doctype html><html><body></body></html>", {
    url: "http://localhost/", pretendToBeVisual: true
  });
  for (const name of ["window", "document", "navigator", "HTMLElement", "HTMLDetailsElement", "Node"]) {
    Object.defineProperty(globalThis, name, { configurable: true, value: dom.window[name] });
  }
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  window.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} });
  window.scrollTo = () => {};
  window.HTMLElement.prototype.scrollIntoView = () => {};
  window.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  window.HTMLDialogElement.prototype.close = function () { this.open = false; };
  // Import ReactDOM after installing the DOM, so its event system detects a browser.
  React = await import("react");
  ({ act } = React);
  ({ createRoot } = await import("react-dom/client"));
  server = await createServer({
    appType: "custom", logLevel: "silent", server: { middlewareMode: true },
    optimizeDeps: { noDiscovery: true, include: [] }
  });
  ({ ConversationScreen } = await server.ssrLoadModule("/src/conversation/ConversationScreen.tsx"));
  ({ ConversationComposer } = await server.ssrLoadModule("/src/conversation/components/ConversationComposer.tsx"));
  ({ useAnswerSettings } = await server.ssrLoadModule("/src/conversation/behavior/useAnswerSettings.ts"));
  globalThis.fetch = async (url, init) => {
    assert.equal(url, "/api/projects/current/question", "tests must use only the mocked complete-answer endpoint");
    assert.equal(init.method, "POST");
    const body = JSON.parse(init.body);
    requests.push(body);
    if (failNextRequest) {
      failNextRequest = false;
      return new Response(JSON.stringify({ detail: "Synthetic temporary failure" }), { status: 503 });
    }
    return new Response(JSON.stringify({
      answer: "Synthetic answer.", answer_status: "answered", sources: [],
      archivist_mode: body.archivist_mode,
      historiographical_lens: body.historiographical_lens,
      voice: body.voice, worldview: body.worldview,
      answer_strategy: body.answer_strategy, turn_cost_usd: 0
    }), { status: 200, headers: { "Content-Type": "application/json" } });
  };
});

async function unmount() {
  if (root) await act(async () => root.unmount());
  root = null;
  host?.remove();
  host = null;
}

afterEach(async () => {
  await unmount();
  window.localStorage.clear();
  failNextRequest = false;
});

after(async () => {
  await server?.close();
  dom?.window.close();
  globalThis.fetch = originalFetch;
  delete globalThis.IS_REACT_ACT_ENVIRONMENT;
});

async function mountComponent(component, props) {
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await act(async () => root.render(React.createElement(React.StrictMode, null,
    React.createElement(component, props))));
}

async function mountConversation(features = {}) {
  requests = [];
  await mountComponent(ConversationScreen, {
    project, setNotice: () => {},
    config: { project, exposure_profile: "public_demo", features: {
      cost_ledger: false, conversation_costs: false, full_source_text: false,
      local_tools: false, public_page_locators: true,
      full_context_answers: true, progressive_answers: true, ...features
    } }
  });
}

function element(selector) {
  const result = host.querySelector(selector);
  assert.ok(result, `Expected element: ${selector}`);
  return result;
}

async function click(selector) {
  await act(async () => element(selector).click());
}

async function changeValue(selector, value) {
  const input = element(selector);
  const prototype = input.tagName === "TEXTAREA"
    ? window.HTMLTextAreaElement.prototype : window.HTMLSelectElement.prototype;
  await act(async () => {
    Object.getOwnPropertyDescriptor(prototype, "value").set.call(input, value);
    input.dispatchEvent(new window.Event(input.tagName === "TEXTAREA" ? "input" : "change", { bubbles: true }));
  });
}

async function ask(question) {
  await changeValue("textarea", question);
  await act(async () => element("form.chat-composer").dispatchEvent(
    new window.Event("submit", { bubbles: true, cancelable: true })
  ));
  assert.equal(host.querySelectorAll(".conversation-turn.is-pending").length, 0);
}

function requestFacets(request) {
  return { historiographicalLens: request.historiographical_lens, voice: request.voice, worldview: request.worldview };
}

// Check the composer's presentation boundary directly, without sending a request.
function composerProps(overrides = {}) {
  return {
    location: "thread", project, question: "Synthetic question?", archivistModeId: "professional",
    appearance: "cradle", facets: PROFESSIONAL, answerStrategy: "rag", fullContextAvailable: true,
    responseDelivery: "complete", progressiveAvailable: true, pending: false,
    onQuestionChange() {}, onModeChange() {}, onFacetsChange() {}, onAppearanceChange() {},
    onResetModeDefaults() {}, onAnswerStrategyChange() {}, onResponseDeliveryChange() {},
    onOpenOnboarding() {}, onSubmit(event) { event.preventDefault(); }, ...overrides
  };
}

test("Settings stay absent on landing and expose only available controls with connected labels", async () => {
  requests = [];
  await mountComponent(ConversationComposer, composerProps({ location: "landing" }));
  assert.equal(host.querySelector(".chat-answer-settings-disclosure"), null);
  assert.equal(host.querySelector('input[type="radio"]'), null);
  await unmount();
  await mountComponent(ConversationComposer, composerProps({
    fullContextAvailable: false, progressiveAvailable: false,
    facets: { historiographicalLens: "tragic", voice: "romantic", worldview: "pious" }
  }));
  assert.equal(element(".chat-answer-settings-disclosure").open, false);
  assert.match(element('[data-onboarding-target="settings"]').getAttribute("aria-label"), /Perspective: Custom; theme:/);
  assert.equal(host.querySelector(".chat-evidence-scope"), null);
  assert.equal(host.querySelector(".chat-answer-delivery-options input[value=progressive]"), null);
  assert.equal(host.querySelector(".chat-facet-grid"), null);
  for (const node of host.querySelectorAll("[aria-describedby]")) {
    for (const id of node.getAttribute("aria-describedby").split(/\s+/)) {
      assert.ok(document.getElementById(id), `Accessible description exists: ${id}`);
    }
  }
  for (const label of host.querySelectorAll("label[for]")) {
    assert.ok(document.getElementById(label.htmlFor), `Label target exists: ${label.htmlFor}`);
  }
  assert.deepEqual(requests, []);
});

test("pending answers disable answer choices while leaving theme and tour controls usable", async () => {
  requests = [];
  const changes = [], invokers = [];
  await mountComponent(ConversationComposer, composerProps({
    pending: true,
    onModeChange: (value) => changes.push(["mode", value]),
    onAnswerStrategyChange: (value) => changes.push(["strategy", value]),
    onResponseDeliveryChange: (value) => changes.push(["delivery", value]),
    onAppearanceChange: (value) => changes.push(["theme", value]),
    onOpenOnboarding: (invoker) => invokers.push(invoker)
  }));
  const radios = [...host.querySelectorAll('input[type="radio"]')];
  assert.ok(radios.length > 0);
  for (const radio of radios) {
    assert.equal(radio.disabled, true);
    await act(async () => radio.click());
  }
  assert.equal(element('button[type="submit"]').disabled, true);
  assert.equal(element('select[id^="archivist-appearance-"]').disabled, false);
  await changeValue('select[id^="archivist-appearance-"]', "forest");
  await click(".chat-onboarding-replay");
  assert.deepEqual(changes, [["theme", "forest"]]);
  assert.deepEqual(invokers, [element(".chat-onboarding-replay")]);
  assert.deepEqual(requests, []);
});

test("submission closes Settings before forwarding the event and preserves keyboard composition rules", async () => {
  requests = [];
  const submissions = [];
  const props = composerProps({ onSubmit(event) {
    event.preventDefault();
    submissions.push(element(".chat-answer-settings-disclosure").open);
  } });
  await mountComponent(ConversationComposer, props);
  await click(".chat-answer-settings-disclosure > summary");
  assert.equal(element(".chat-answer-settings-disclosure").open, true);
  async function key(options) {
    const event = new window.KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true, ...options });
    await act(async () => element("textarea").dispatchEvent(event));
    return event;
  }
  assert.equal((await key({ shiftKey: true })).defaultPrevented, false);
  assert.equal((await key({ isComposing: true })).defaultPrevented, false);
  assert.deepEqual(submissions, []);
  assert.equal((await key({})).defaultPrevented, true);
  assert.deepEqual(submissions, [false]);
  await click(".chat-answer-settings-disclosure > summary");
  await click('button[type="submit"]');
  assert.deepEqual(submissions, [false, false]);
  // Rerender the same composer while pending: Enter cannot submit or close Settings.
  await act(async () => root.render(React.createElement(React.StrictMode, null,
    React.createElement(ConversationComposer, { ...props, pending: true }))));
  await click(".chat-answer-settings-disclosure > summary");
  await key({});
  assert.deepEqual(submissions, [false, false]);
  assert.equal(element(".chat-answer-settings-disclosure").open, true);
  assert.deepEqual(requests, []);
});

test("conversation settings affect future questions without changing previous turns or the theme", async () => {
  await mountConversation();
  await ask("First synthetic question?");
  assert.equal(requests[0].archivist_mode, "professional");
  assert.deepEqual(requestFacets(requests[0]), PROFESSIONAL);
  assert.equal(requests[0].answer_strategy, "rag");
  const firstTurn = element(".conversation-turn").innerHTML;

  await changeValue('select[id^="archivist-appearance-"]', "forest");
  await click('input[name^="archivist-perspective-"][value="pollyanna"]');
  await click('input[name^="archivist-evidence-scope-"][value="full_context"]');
  assert.equal(document.documentElement.dataset.vibe, "forest");
  assert.equal(element(".conversation-turn").innerHTML, firstTurn);
  await ask("Second synthetic question?");
  assert.equal(requests[1].archivist_mode, "pollyanna");
  assert.deepEqual(requestFacets(requests[1]), POLLYANNA);
  assert.equal(requests[1].answer_strategy, "full_context");

  await click(".new-conversation-button");
  assert.equal(host.querySelector(".conversation-thread"), null);
  await ask("A fresh synthetic thread?");
  assert.equal(requests[2].archivist_mode, "pollyanna");
  assert.deepEqual(requestFacets(requests[2]), POLLYANNA);
  assert.equal(requests[2].answer_strategy, "full_context");
  assert.deepEqual(requests[2].history, []);
  assert.equal(document.documentElement.dataset.vibe, "forest");

  await unmount();
  await mountConversation();
  await ask("A new visit?");
  assert.equal(requests[0].archivist_mode, "professional");
  assert.deepEqual(requestFacets(requests[0]), PROFESSIONAL);
  assert.equal(requests[0].answer_strategy, "rag");
  assert.equal(document.documentElement.dataset.vibe, "cradle");
});

test("conversation retries retain the failed turn's settings after the reader changes perspective", async () => {
  await mountConversation();
  failNextRequest = true;
  await ask("A synthetic retry?");
  assert.ok(host.querySelector(".conversation-turn.is-error"));
  await click('input[name^="archivist-perspective-"][value="pollyanna"]');
  await click(".turn-error button");
  assert.equal(requests.length, 2);
  assert.equal(requests[1].archivist_mode, "professional");
  assert.deepEqual(requestFacets(requests[1]), PROFESSIONAL);
  assert.equal(requests[1].turn_id, requests[0].turn_id);
  assert.ok(host.querySelector(".conversation-turn.is-complete"));
  assert.equal(element('input[name^="archivist-perspective-"][value="pollyanna"]').checked, true);
});

test("conversation delivery preference is saved but unavailable controls cannot enable it", async () => {
  await mountConversation();
  await ask("A synthetic starting question?");
  await click('input[name^="archivist-answer-delivery-"][value="progressive"]');
  assert.equal(window.localStorage.getItem(DELIVERY_KEY), "progressive");
  await unmount();

  await mountConversation({ progressive_answers: false, full_context_answers: false });
  await ask("A visit without experimental features?");
  assert.equal(requests.length, 1, "unavailable progressive delivery must use the complete endpoint");
  assert.equal(requests[0].answer_strategy, "rag");
  assert.equal(host.querySelector('input[value="progressive"]'), null);
  assert.equal(host.querySelector('input[value="full_context"]'), null);
  assert.equal(window.localStorage.getItem(DELIVERY_KEY), "progressive", "availability must not overwrite the saved preference");
});

// Expose the hook's actions through small DOM controls, including the facet
// overrides that the product currently keeps hidden. React still owns all state.
function SettingsHarness({ progressiveAvailable = true, id = "settings" }) {
  const settings = useAnswerSettings(progressiveAvailable);
  const actions = [
    ["pollyanna", () => settings.changeArchivistMode("pollyanna")],
    ["essential", () => settings.changeArchivistMode("essential")],
    ["customize", () => settings.setFacets({
      historiographicalLens: "tragic", voice: "romantic", worldview: "pious"
    })],
    ["reset", settings.resetModeOverrides],
    ["full-book", () => settings.setAnswerStrategy("full_context")],
    ["progressive", () => settings.changeResponseDelivery("progressive")],
    ["complete", () => settings.changeResponseDelivery("complete")]
  ];
  return React.createElement("section", { id },
    React.createElement("output", { "data-settings": true }, JSON.stringify({
      archivistModeId: settings.archivistModeId, facets: settings.facets,
      answerStrategy: settings.answerStrategy, responseDelivery: settings.responseDelivery
    })),
    ...actions.map(([name, onClick]) => React.createElement("button", {
      key: name, type: "button", "data-action": name, onClick
    }, name))
  );
}

function settingsState(id = "settings") {
  return JSON.parse(element(`#${id} output`).textContent);
}

test("answer settings start in Professional/RAG/complete and reset per visit", async () => {
  await mountComponent(SettingsHarness, {});
  assert.deepEqual(settingsState(), {
    archivistModeId: "professional", facets: PROFESSIONAL,
    answerStrategy: "rag", responseDelivery: "complete"
  });
  await click('[data-action="pollyanna"]');
  await click('[data-action="customize"]');
  await click('[data-action="full-book"]');
  assert.equal(window.localStorage.length, 0, "mode, facets, and strategy are not persistent preferences");
  await unmount();
  await mountComponent(SettingsHarness, {});
  assert.deepEqual(settingsState(), {
    archivistModeId: "professional", facets: PROFESSIONAL,
    answerStrategy: "rag", responseDelivery: "complete"
  });
});

test("resetting overrides restores the selected mode without resetting scope or delivery", async () => {
  await mountComponent(SettingsHarness, {});
  await click('[data-action="pollyanna"]');
  await click('[data-action="customize"]');
  assert.deepEqual(settingsState().facets, {
    historiographicalLens: "tragic", voice: "romantic", worldview: "pious"
  });
  await click('[data-action="full-book"]');
  await click('[data-action="progressive"]');
  await click('[data-action="reset"]');
  assert.deepEqual(settingsState(), {
    archivistModeId: "pollyanna", facets: POLLYANNA,
    answerStrategy: "full_context", responseDelivery: "progressive"
  });
  await click('[data-action="customize"]');
  await click('[data-action="essential"]');
  assert.deepEqual(settingsState(), {
    archivistModeId: "essential",
    facets: { historiographicalLens: "evidence_first", voice: "scholarly", worldview: "none" },
    answerStrategy: "full_context", responseDelivery: "progressive"
  }, "mode selection replaces overrides while preserving the other settings");
});

test("delivery restores valid saved choices, rejects unknown values, and saves changes", async () => {
  for (const [stored, expected] of [["progressive", "progressive"], ["complete", "complete"], ["unknown", "complete"]]) {
    window.localStorage.setItem(DELIVERY_KEY, stored);
    await mountComponent(SettingsHarness, {});
    assert.equal(settingsState().responseDelivery, expected);
    await unmount();
  }
  await mountComponent(SettingsHarness, {});
  await click('[data-action="progressive"]');
  assert.equal(window.localStorage.getItem(DELIVERY_KEY), "progressive");
  await unmount();
  await mountComponent(SettingsHarness, {});
  assert.equal(settingsState().responseDelivery, "progressive");
  await click('[data-action="complete"]');
  assert.equal(settingsState().responseDelivery, "complete");
  assert.equal(window.localStorage.getItem(DELIVERY_KEY), "complete");
});

test("unavailable progressive delivery stays complete without overwriting the preference", async () => {
  window.localStorage.setItem(DELIVERY_KEY, "progressive");
  await mountComponent(SettingsHarness, { progressiveAvailable: false });
  assert.equal(settingsState().responseDelivery, "complete");
  await click('[data-action="progressive"]');
  assert.equal(settingsState().responseDelivery, "complete");
  assert.equal(window.localStorage.getItem(DELIVERY_KEY), "progressive");
});

test("storage access and read/write failures do not prevent an in-page delivery change", async () => {
  const originalStorage = Object.getOwnPropertyDescriptor(window, "localStorage");
  try {
    for (const descriptor of [
      { get() { throw new Error("Synthetic denied storage"); } },
      { value: {
        getItem() { throw new Error("Synthetic read failure"); },
        setItem() { throw new Error("Synthetic write failure"); }
      } }
    ]) {
      Object.defineProperty(window, "localStorage", { configurable: true, ...descriptor });
      await mountComponent(SettingsHarness, {});
      assert.equal(settingsState().responseDelivery, "complete");
      await click('[data-action="progressive"]');
      assert.equal(settingsState().responseDelivery, "progressive");
      await unmount();
    }
  } finally {
    Object.defineProperty(window, "localStorage", originalStorage);
  }
});

test("separate hook instances keep independent live settings", async () => {
  function TwoReaders() {
    return React.createElement(React.Fragment, null,
      React.createElement(SettingsHarness, { id: "first" }),
      React.createElement(SettingsHarness, { id: "second" })
    );
  }
  await mountComponent(TwoReaders, {});
  await click('#first [data-action="pollyanna"]');
  await click('#first [data-action="customize"]');
  await click('#first [data-action="full-book"]');
  await click('#first [data-action="progressive"]');
  assert.deepEqual(settingsState("second"), {
    archivistModeId: "professional", facets: PROFESSIONAL,
    answerStrategy: "rag", responseDelivery: "complete"
  });
  assert.equal(settingsState("first").archivistModeId, "pollyanna");
  assert.equal(settingsState("first").responseDelivery, "progressive");
});
