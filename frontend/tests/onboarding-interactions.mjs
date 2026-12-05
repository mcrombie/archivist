/**
 * Plain language: Check that the optional tour and source tips guide the reader
 * without changing the conversation or forgetting what has been acknowledged.
 *
 * Technical role: Mount React in jsdom, mock answer requests and browser geometry,
 * and exercise replay, focus, modal coordination, and persisted source-tip actions.
 * Geometry/dialog stubs support logic checks, not real-browser layout verification.
 */
import assert from "node:assert/strict";
import { after, afterEach, before, beforeEach, test } from "node:test";
import { JSDOM } from "jsdom";
import { createServer } from "vite";

const STORAGE_KEY = "archivist:onboarding:v1";
const initialState = { version: 1, tour: "unseen", sourcesTip: "pending" };
const project = {
  id: "current", name: "Synthetic manuscript", created_at: "", updated_at: "",
  settings: { ignore_existing_index: true, consult_existing_index: false },
  source_files: [], ignored_documents: [], existing_index_documents: [],
  stats: { source_files: 1, chunks: 3, searchable_chunks: 3, existing_index_chunks: 0 },
  embedded: true, embedded_chunks: 3
};
const source = {
  kind: "public_locator", source_number: 1, citation_label: "Synthetic edition, p. 1",
  title: "Synthetic reference", edition: { id: "synthetic", name: "Synthetic edition", locator_kind: "page" },
  locator: { start: "1", end: "1", label: "p. 1" }, excerpt: "Synthetic supporting excerpt."
};
let dom;
let server;
let React;
let act;
let createRoot;
let ConversationScreen;
let onboarding;
let root;
let host;
let requests;
let outcome;
let frameId = 0;
const frames = new Map();
const originalFetch = globalThis.fetch;

before(async () => {
  dom = new JSDOM("<!doctype html><html><body></body></html>", {
    url: "http://localhost/", pretendToBeVisual: true
  });
  for (const name of ["window", "document", "navigator", "HTMLElement", "HTMLDetailsElement", "Node"]) {
    Object.defineProperty(globalThis, name, { configurable: true, value: dom.window[name] });
  }
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
  window.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} });
  window.scrollTo = () => {};
  window.HTMLElement.prototype.scrollIntoView = () => {};
  // jsdom does not lay out elements. Give the tour stable, visible target bounds.
  window.HTMLElement.prototype.getBoundingClientRect = () => new window.DOMRect(40, 40, 400, 100);
  window.requestAnimationFrame = (callback) => { frames.set(++frameId, callback); return frameId; };
  window.cancelAnimationFrame = (id) => frames.delete(id);
  window.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  window.HTMLDialogElement.prototype.close = function () {
    if (!this.open) return;
    this.open = false;
    this.dispatchEvent(new window.Event("close"));
  };
  // ReactDOM must detect the DOM before its event system is initialized.
  React = await import("react");
  ({ act } = React);
  ({ createRoot } = await import("react-dom/client"));
  server = await createServer({
    appType: "custom", logLevel: "silent", server: { middlewareMode: true },
    optimizeDeps: { noDiscovery: true, include: [] }
  });
  ({ ConversationScreen } = await server.ssrLoadModule("/src/conversation/ConversationScreen.tsx"));
  onboarding = await server.ssrLoadModule("/src/onboarding/onboarding.ts");
  globalThis.fetch = async (url, init) => {
    requests.push({ url, method: init?.method });
    assert.equal(url, "/api/projects/current/question", "only the mocked question endpoint is allowed");
    assert.equal(init.method, "POST");
    const body = JSON.parse(init.body);
    if (outcome === "error") {
      return new Response(JSON.stringify({ detail: "Synthetic temporary failure" }), {
        status: 503, headers: { "Content-Type": "application/json" }
      });
    }
    return new Response(JSON.stringify({
      answer: outcome === "sources" ? "Synthetic answer. [Source 1]" : "Synthetic reply without sources.",
      answer_status: "answered", sources: outcome === "sources" ? [source] : [],
      archivist_mode: body.archivist_mode, historiographical_lens: body.historiographical_lens,
      voice: body.voice, worldview: body.worldview, answer_strategy: body.answer_strategy,
      turn_cost_usd: 0.01
    }), { status: 200, headers: { "Content-Type": "application/json" } });
  };
});

beforeEach(() => {
  requests = [];
  outcome = "no-sources";
  window.localStorage.clear();
  // The existing persistence helper keeps a page-local fallback. Reset that too.
  onboarding.persistOnboardingState(initialState);
  window.localStorage.removeItem(STORAGE_KEY);
});

async function settle() {
  // Native details toggle events are queued separately from React's updates.
  await act(async () => { await new Promise((resolve) => window.setTimeout(resolve, 0)); });
  for (let count = 0; frames.size && count < 12; count++) {
    const callbacks = [...frames.values()];
    frames.clear();
    await act(async () => { for (const callback of callbacks) callback(0); });
  }
  assert.equal(frames.size, 0, "animation work should settle");
}

async function unmount() {
  if (root) await act(async () => root.unmount());
  root = null;
  host?.remove();
  host = null;
  frames.clear();
}

afterEach(unmount);
after(async () => {
  await server?.close();
  dom?.window.close();
  globalThis.fetch = originalFetch;
  delete globalThis.IS_REACT_ACT_ENVIRONMENT;
  delete globalThis.ResizeObserver;
});

async function mount() {
  host = document.createElement("div");
  document.body.append(host);
  root = createRoot(host);
  await act(async () => root.render(React.createElement(React.StrictMode, null,
    React.createElement(ConversationScreen, {
      project, setNotice: () => {},
      config: { project, exposure_profile: "public_demo", features: {
        cost_ledger: false, conversation_costs: true, full_source_text: false,
        local_tools: false, public_page_locators: true,
        full_context_answers: false, progressive_answers: false
      } }
    }))));
  await settle();
}

function element(selector) {
  const node = host.querySelector(selector);
  assert.ok(node, `Expected element: ${selector}`);
  return node;
}

async function click(selector) {
  const node = element(selector);
  await act(async () => { node.focus(); node.click(); });
  await settle();
  return node;
}

async function ask(question, nextOutcome = "no-sources") {
  outcome = nextOutcome;
  await act(async () => {
    const input = element("textarea");
    Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value").set.call(input, question);
    input.dispatchEvent(new window.Event("input", { bubbles: true }));
  });
  await act(async () => element("form.chat-composer").dispatchEvent(
    new window.Event("submit", { bubbles: true, cancelable: true })
  ));
  await settle();
  assert.equal(host.querySelector(".conversation-turn.is-pending"), null);
}

function storedState() {
  return JSON.parse(window.localStorage.getItem(STORAGE_KEY));
}

test("a fresh visit waits for an explicit tour request and makes no answer request", async () => {
  await mount();
  assert.equal(element(".onboarding-tour-dialog").open, false);
  assert.equal(host.querySelector(".sources-onboarding-tip"), null);
  assert.equal(storedState(), null);
  assert.deepEqual(requests, []);
});

test("completing a landing-page replay preserves progress and returns focus to its opener", async () => {
  const saved = { version: 1, tour: "completed", sourcesTip: "pending" };
  onboarding.persistOnboardingState(saved);
  await mount();
  const opener = await click(".chat-evidence-caveat button");
  assert.equal(element(".onboarding-tour-dialog").open, true);
  assert.equal(document.activeElement, element("#onboarding-tour-title"));
  await click(".onboarding-tour-next");
  assert.match(element("#onboarding-tour-title").textContent, /Begin with a question/);
  assert.equal(element(".onboarding-tour-progress").textContent, "1 of 1");
  await click(".onboarding-tour-next");
  assert.equal(element(".onboarding-tour-dialog").open, false);
  assert.equal(document.activeElement, opener);
  assert.deepEqual(storedState(), saved);
  assert.deepEqual(requests, []);
  assert.equal(host.querySelector(".conversation-thread"), null);
});

test("closing an unseen reader's replay does not record a skipped tour or suppress the source tip", async () => {
  await mount();
  const opener = await click(".chat-evidence-caveat button");
  await click(".onboarding-tour-close");
  assert.equal(element(".onboarding-tour-dialog").open, false);
  assert.equal(document.activeElement, opener);
  assert.equal(storedState(), null);
  assert.deepEqual(requests, []);
  await ask("Synthetic evidence question?", "sources");
  assert.ok(host.querySelector(".sources-onboarding-tip"));
});

test("Escape closes a thread replay and restores the Settings opener without altering progress", async () => {
  const saved = { version: 1, tour: "skipped", sourcesTip: "skipped" };
  onboarding.persistOnboardingState(saved);
  await mount();
  await ask("Synthetic thread question?");
  await click(".chat-answer-settings-disclosure > summary");
  const opener = await click(".chat-onboarding-replay");
  await click(".onboarding-tour-next");
  assert.equal(element(".onboarding-tour-progress").textContent, "1 of 2");
  await click(".onboarding-tour-next");
  assert.equal(element(".onboarding-tour-progress").textContent, "2 of 2");
  const cancel = new window.Event("cancel", { cancelable: true });
  await act(async () => element(".onboarding-tour-dialog").dispatchEvent(cancel));
  await settle();
  assert.equal(cancel.defaultPrevented, true);
  assert.equal(element(".onboarding-tour-dialog").open, false);
  assert.equal(document.activeElement, opener);
  assert.deepEqual(storedState(), saved);
  assert.equal(requests.length, 1);
});

test("opening replay closes an already-open conversation cost sheet", async () => {
  await mount();
  await ask("Synthetic cost question?");
  await click(".chat-answer-settings-disclosure > summary");
  await click(".cost-meter");
  assert.equal(element("#archivist-conversation-cost").open, true);
  // Programmatically trigger replay while another modal is open to check the
  // coordinator's guard. jsdom does not emulate the browser's inert top layer.
  await click(".chat-onboarding-replay");
  assert.equal(element("#archivist-conversation-cost").open, false);
  assert.equal(element(".onboarding-tour-dialog").open, true);
  assert.equal(requests.length, 1);
});

test("only the first completed turn with sources gets the pending tip, and acknowledgement persists", async () => {
  await mount();
  await ask("Synthetic reply without evidence?");
  assert.equal(host.querySelector(".sources-onboarding-tip"), null);
  await ask("Synthetic failed request?", "error");
  assert.equal(host.querySelector(".sources-onboarding-tip"), null);
  await ask("Synthetic evidence question?", "sources");
  assert.equal(host.querySelectorAll(".sources-onboarding-tip").length, 1);
  assert.equal(element(".sources-onboarding-tip").closest(".conversation-turn").querySelector("h2").textContent,
    "Synthetic evidence question?");
  await ask("Another synthetic evidence question?", "sources");
  assert.equal(host.querySelectorAll(".sources-onboarding-tip").length, 1);
  await click(".sources-onboarding-tip-actions button");
  assert.equal(host.querySelector(".sources-onboarding-tip"), null);
  assert.deepEqual(storedState(), { ...initialState, sourcesTip: "seen" });
  await unmount();
  await mount();
  await ask("A remounted conversation?", "sources");
  assert.equal(host.querySelector(".sources-onboarding-tip"), null);
});

test("dismissing the Sources tip records skipped and keeps it hidden on later turns", async () => {
  await mount();
  await ask("Synthetic evidence question?", "sources");
  await click('[aria-label="Dismiss the Sources tip"]');
  assert.deepEqual(storedState(), { ...initialState, sourcesTip: "skipped" });
  await ask("Another synthetic evidence question?", "sources");
  assert.equal(host.querySelector(".sources-onboarding-tip"), null);
});

test("expanding Sources acknowledges the pending tip without sending another question", async () => {
  await mount();
  await ask("Synthetic evidence question?", "sources");
  await click(".turn-sources-disclosure > summary");
  assert.equal(element(".turn-sources-disclosure").open, true);
  assert.deepEqual(storedState(), { ...initialState, sourcesTip: "seen" });
  assert.equal(host.querySelector(".sources-onboarding-tip"), null);
  assert.equal(requests.length, 1);
});
