/**
 * Plain language: Check the journey from submitting a question to receiving an
 * answer, recovering from a failure, and beginning a fresh conversation.
 *
 * Technical role: Exercise ConversationScreen in React/jsdom with deferred HTTP replies
 * and controlled NDJSON streams. Inspect rendered states and serialized requests;
 * all data is synthetic, with no backend or provider access or layout assertions.
 */
import assert from "node:assert/strict";
import { after, afterEach, before, beforeEach, test } from "node:test";
import { JSDOM } from "jsdom";
import { createServer } from "vite";

const project = {
  id: "current", name: "Synthetic manuscript", created_at: "", updated_at: "",
  settings: { ignore_existing_index: true, consult_existing_index: false },
  source_files: [], ignored_documents: [], existing_index_documents: [],
  stats: { source_files: 1, chunks: 3, searchable_chunks: 3, existing_index_chunks: 0 },
  embedded: true, embedded_chunks: 3
};
const budget = { monthly_budget_usd: null, warning_threshold_percent: 80, hard_limit_enabled: false,
  percent_used: null, remaining_usd: null, warning: false, exceeded: false };
const costs = { currency: "USD", pricing_version: "synthetic", accuracy: "estimated",
  tracking_started_at: null, turn_usd: 0.01, conversation_usd: 0.01, month_usd: 1,
  all_time_usd: 1, unpriced_events: 0, budget, operations: [], recent_events: [] };
let dom, server, React, act, createRoot, ConversationScreen, root, host;
let requests, costRequests, notices, confirmations, confirmationAnswer;
const originalFetch = globalThis.fetch;
const streams = new Set();
const json = (data, status = 200) => new Response(JSON.stringify(data), {
  status, headers: { "Content-Type": "application/json" }
});

before(async () => {
  dom = new JSDOM("<!doctype html><html><body></body></html>", { url: "http://localhost/", pretendToBeVisual: true });
  for (const name of ["window", "document", "navigator", "HTMLElement", "HTMLDetailsElement", "Node"]) {
    Object.defineProperty(globalThis, name, { configurable: true, value: dom.window[name] });
  }
  globalThis.IS_REACT_ACT_ENVIRONMENT = true;
  window.matchMedia = () => ({ matches: true, addEventListener() {}, removeEventListener() {} });
  window.scrollTo = () => {};
  window.HTMLElement.prototype.scrollIntoView = () => {};
  window.HTMLDialogElement.prototype.showModal = function () { this.open = true; };
  window.HTMLDialogElement.prototype.close = function () { this.open = false; };
  window.confirm = (message) => { confirmations.push(message); return confirmationAnswer; };
  React = await import("react");
  ({ act } = React);
  ({ createRoot } = await import("react-dom/client"));
  server = await createServer({ appType: "custom", logLevel: "silent", server: { middlewareMode: true },
    optimizeDeps: { noDiscovery: true, include: [] } });
  ({ ConversationScreen } = await server.ssrLoadModule("/src/conversation/ConversationScreen.tsx"));
  globalThis.fetch = (url, init) => {
    if (url.startsWith("/api/costs/summary?")) {
      costRequests.push(url);
      return Promise.resolve(json(costs));
    }
    if (url === "/api/costs/settings" && (!init?.method || init.method === "GET")) {
      return Promise.resolve(json(budget));
    }
    assert.match(url, /^\/api\/projects\/current\/question(?:\/progressive)?$/,
      "only synthetic question and cost endpoints are allowed");
    assert.equal(init.method, "POST");
    return new Promise((resolve, reject) => requests.push({ url, body: JSON.parse(init.body), resolve, reject }));
  };
});

beforeEach(() => {
  requests = []; costRequests = []; notices = []; confirmations = []; confirmationAnswer = false;
  window.localStorage.clear();
});
afterEach(async () => {
  if (root) await act(async () => root.unmount());
  root = null;
  host?.remove(); host = null;
  for (const controller of streams) { try { controller.close(); } catch {} }
  streams.clear();
});
after(async () => {
  await server?.close(); dom?.window.close(); globalThis.fetch = originalFetch;
  delete globalThis.IS_REACT_ACT_ENVIRONMENT;
});

async function mount({ publicDemo = false, progressive = false, ledger = false } = {}) {
  if (progressive) window.localStorage.setItem("archivist.answer-delivery.v1", "progressive");
  host = document.createElement("div"); document.body.append(host); root = createRoot(host);
  await act(async () => root.render(React.createElement(React.StrictMode, null, React.createElement(ConversationScreen, {
    project, setNotice: (notice) => notices.push(notice),
    config: { project, exposure_profile: publicDemo ? "public_demo" : "development", features: {
      cost_ledger: ledger, conversation_costs: false, full_source_text: false, local_tools: false,
      public_page_locators: true, full_context_answers: true, progressive_answers: true
    } }
  }))));
}
function element(selector) {
  const result = host.querySelector(selector); assert.ok(result, `Expected ${selector}`); return result;
}
async function click(selector) { await act(async () => element(selector).click()); }
async function type(value) {
  await act(async () => {
    const input = element("textarea");
    Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, "value").set.call(input, value);
    input.dispatchEvent(new window.Event("input", { bubbles: true }));
  });
}
async function submit(value) {
  await type(value);
  const event = new window.Event("submit", { bubbles: true, cancelable: true });
  await act(async () => element("form.chat-composer").dispatchEvent(event));
  assert.equal(event.defaultPrevented, true);
  return requests.at(-1);
}
function result(request, overrides = {}) {
  const body = request.body;
  return { answer: "Synthetic final answer.", answer_status: "answered", sources: [],
    archivist_mode: body.archivist_mode, historiographical_lens: body.historiographical_lens,
    voice: body.voice, worldview: body.worldview, answer_strategy: body.answer_strategy,
    turn_cost_usd: 0.01, ...overrides };
}
async function complete(request, overrides = {}) {
  await act(async () => request.resolve(json(result(request, overrides))));
}
async function fail(request, status = 503, detail = "Synthetic temporary failure") {
  await act(async () => request.resolve(json({ detail }, status)));
}
async function openStream(request) {
  let controller, sequence = 0, cancelled = false;
  const stream = new ReadableStream({
    start(value) { controller = value; streams.add(value); },
    // The real client cancels its reader when parsing exits, including on errors.
    cancel() { cancelled = true; streams.delete(controller); }
  });
  await act(async () => request.resolve(new Response(stream, { headers: { "Content-Type": "application/x-ndjson" } })));
  return {
    async send(frame) {
      await act(async () => controller.enqueue(new TextEncoder().encode(JSON.stringify({
        schema: "archivist.answer_stream/2", sequence: sequence++, ...frame
      }) + "\n")));
    },
    async close() { if (!cancelled) await act(async () => controller.close()); streams.delete(controller); }
  };
}

test("submission trims input, clears the draft, and blocks empty or concurrent requests", async () => {
  await mount();
  await submit("   ");
  assert.equal(requests.length, 0);
  assert.equal(host.querySelector(".conversation-thread"), null);
  const first = await submit("  Synthetic question?  ");
  assert.equal(first.body.question, "Synthetic question?");
  assert.equal(first.body.n_results, 5);
  assert.equal(element("textarea").value, "");
  assert.equal(host.querySelectorAll(".conversation-turn.is-pending").length, 1);
  await submit("Another question while pending?");
  await click(".new-conversation-button");
  assert.equal(requests.length, 1);
  assert.equal(host.querySelectorAll(".conversation-turn").length, 1);
  await complete(first);
  assert.ok(host.querySelector(".conversation-turn.is-complete"));
  assert.equal(element("textarea").value, "Another question while pending?");
});

test("development history includes only the last six completed turns and uses resolved evidence text", async () => {
  await mount();
  const failed = await submit("Failed question?"); await fail(failed);
  for (let i = 0; i < 7; i++) {
    const request = await submit(`Question ${i}?`);
    await complete(request, { resolved_query: `  Resolved ${i}?  `,
      answer: `Character introduction\n\nEvidence ${i}.\n\nCharacter conclusion` });
  }
  const next = await submit("Follow up?");
  assert.deepEqual(next.body.history, Array.from({ length: 6 }, (_, i) => ({
    question: `Resolved ${i + 1}?`, answer: `Evidence ${i + 1}.`, archivist_mode: "professional"
  })));
  await complete(next);
});

test("public requests retain their narrower history and omit development-only fields", async () => {
  await mount({ publicDemo: true });
  await complete(await submit("Earlier?"));
  await complete(await submit("Latest?"), { resolved_query: "q".repeat(4100),
    answer: `Intro\n\n${"a".repeat(12100)}\n\nEnd` });
  const next = await submit("Follow up?");
  assert.deepEqual(next.body.history, [{ question: "q".repeat(1500), answer: "a".repeat(1000), archivist_mode: "professional" }]);
  assert.equal("n_results" in next.body, false);
  assert.equal("allow_over_budget" in next.body, false);
  await complete(next);
});

test("retry reuses the original ID, options, and preceding history after later turns and setting changes", async () => {
  await mount();
  await complete(await submit("Before failure?"), { answer: "Earlier evidence." });
  const failed = await submit("Failed question?"); await fail(failed);
  await click('input[name^="archivist-perspective-"][value="pollyanna"]');
  await click('input[name^="archivist-evidence-scope-"][value="full_context"]');
  await complete(await submit("After failure?"));
  await click(".turn-error button");
  const retry = requests.at(-1);
  assert.deepEqual(retry.body, failed.body);
  assert.equal(host.querySelectorAll(".conversation-turn").length, 3);
  assert.equal(host.querySelectorAll(".conversation-turn.is-pending").length, 1);
  await complete(retry);
  assert.equal(host.querySelectorAll(".conversation-turn.is-complete").length, 3);
});

test("a fresh thread gets a new conversation ID and empty history while retaining chosen settings", async () => {
  await mount({ ledger: true });
  const first = await submit("First thread?"); await complete(first);
  await click('input[name^="archivist-perspective-"][value="pollyanna"]');
  await click('input[name^="archivist-evidence-scope-"][value="full_context"]');
  await type("Draft to discard");
  await click(".new-conversation-button");
  assert.equal(host.querySelector(".conversation-thread"), null);
  assert.equal(element("textarea").value, "");
  const next = await submit("New thread?");
  assert.notEqual(next.body.conversation_id, first.body.conversation_id);
  assert.notEqual(next.body.turn_id, first.body.turn_id);
  assert.deepEqual(next.body.history, []);
  assert.equal(next.body.archivist_mode, "pollyanna");
  assert.equal(next.body.answer_strategy, "full_context");
  assert.equal(new URL(costRequests.at(-1), "http://localhost").searchParams.get("conversation_id"), next.body.conversation_id);
  await complete(next);
});

test("local budget approval requires confirmation and retries the same turn with its override", async () => {
  await mount();
  const first = await submit("Budget test?"); await fail(first, 402, "Synthetic cost limit");
  assert.match(element(".turn-error").textContent, /monthly cost limit/);
  await click(".turn-error button");
  assert.equal(confirmations.length, 1);
  assert.equal(requests.length, 1);
  confirmationAnswer = true;
  await click(".turn-error button");
  assert.deepEqual(requests[1].body, { ...first.body, allow_over_budget: true });
  await complete(requests[1]);
});

test("rejected answers and exhausted credits become errors rather than released answers", async () => {
  await mount();
  for (const status of ["generation_contract_failed", "corpus_integrity_failed", "provider_credits_exhausted"]) {
    const request = await submit(`Synthetic ${status}?`);
    await complete(request, { answer_status: status, answer: "Synthetic failure explanation." });
    assert.equal(host.querySelectorAll(".archivist-response").length, 0);
    assert.ok(host.querySelector(".conversation-turn.is-error"));
  }
  assert.match(host.textContent, /out of usage credits/);
  const transport = await submit("Synthetic HTTP credit failure?");
  await fail(transport, 503, { code: "provider_credits_exhausted", message: "Synthetic exhausted credits" });
  assert.match(host.querySelectorAll(".turn-error")[3].textContent, /out of usage credits/);
});

test("answer costs are accepted directly; missing costs and failed requests refresh the ledger", async () => {
  await mount({ ledger: true });
  const initial = costRequests.length;
  await complete(await submit("Included costs?"), { costs: { ...costs, month_usd: 7 } });
  assert.equal(costRequests.length, initial);
  assert.match(element(".cost-meter").textContent, /7\.00/);
  await complete(await submit("Missing costs?"));
  assert.equal(costRequests.length, initial + 1);
  await fail(await submit("Failed after possible spend?"));
  assert.equal(costRequests.length, initial + 2);
});

test("progressive activity and checked claims are replaced by the final answer", async () => {
  await mount({ progressive: true });
  const request = await submit("Progressive question?");
  assert.match(request.url, /\/progressive$/);
  const stream = await openStream(request);
  await stream.send({ type: "stage", stage: "accepted", message: "Synthetic accepted" });
  await stream.send({ type: "stage", stage: "generating_answer", message: "Synthetic generating" });
  await stream.send({ type: "heartbeat" });
  assert.match(element(".progressive-activity").textContent, /Active/);
  await stream.send({ type: "checked_claim", claim_index: 1, paragraph: 1, text: "Synthetic partial [Source 1]." });
  assert.match(element(".progressive-claims-copy").textContent, /Synthetic partial/);
  assert.equal(host.querySelector(".archivist-response"), null);
  await stream.send({ type: "stage", stage: "validating_answer", message: "Synthetic checks" });
  await stream.send({ type: "complete", result: result(request, {
    answer: "Synthetic partial [Source 1]. Synthetic final answer."
  }) }); await stream.close();
  assert.equal(host.querySelector(".archivist-progressive"), null);
  assert.match(element(".archivist-response").textContent, /Synthetic final answer/);
  assert.equal(requests.length, 1);
});

for (const status of [404, 405, 501]) {
  test(`unsupported progressive endpoint (${status}) falls back once with the same request identity`, async () => {
    await mount({ progressive: true });
    const first = await submit("Unavailable progressive?"); await fail(first, status);
    assert.equal(requests.length, 2);
    assert.equal(requests[1].url, "/api/projects/current/question");
    assert.deepEqual(requests[1].body, first.body);
    assert.equal(notices.length, 1);
    assert.match(notices[0].text, /returning a complete answer/);
    await complete(requests[1]);
    assert.match(element(".conversation-turn").textContent, /Complete · Fallback/);
  });
}

test("a broken stream clears partial claims without an automatic repeat; explicit retry keeps progressive delivery", async () => {
  await mount({ progressive: true });
  const first = await submit("Broken stream?"); const stream = await openStream(first);
  await stream.send({ type: "stage", stage: "accepted", message: "Synthetic accepted" });
  await stream.send({ type: "stage", stage: "generating_answer", message: "Synthetic generating" });
  await stream.send({ type: "checked_claim", claim_index: 1, paragraph: 1, text: "Synthetic partial [Source 1]." });
  await stream.close();
  assert.equal(requests.length, 1);
  assert.equal(host.querySelector(".progressive-claims-copy"), null);
  assert.ok(host.querySelector(".turn-error"));
  await click('input[name^="archivist-answer-delivery-"][value="complete"]');
  await click(".turn-error button");
  const retry = requests[1];
  assert.equal(retry.url, first.url); assert.deepEqual(retry.body, first.body);
  const retryStream = await openStream(retry);
  await retryStream.send({ type: "stage", stage: "accepted", message: "Synthetic accepted" });
  await retryStream.send({ type: "stage", stage: "validating_answer", message: "Synthetic checks" });
  await retryStream.send({ type: "complete", result: result(retry) }); await retryStream.close();
  assert.ok(host.querySelector(".conversation-turn.is-complete"));
});

test("ordinary progressive HTTP failures do not fall back to another answer request", async () => {
  await mount({ progressive: true });
  await fail(await submit("Server failure?"), 503);
  assert.equal(requests.length, 1);
  assert.equal(notices.length, 0);
  assert.ok(host.querySelector(".turn-error"));
});

for (const publicDemo of [true, false]) {
  test(`question limits preserve an overlong draft without sending it (${publicDemo ? "public" : "development"})`, async () => {
    await mount({ publicDemo });
    const limit = publicDemo ? 1500 : 4000;
    assert.equal(element("textarea").maxLength, limit);
    await submit("q".repeat(limit + 1));
    assert.equal(requests.length, 0);
    assert.equal(element("textarea").value.length, limit + 1);
    assert.equal(notices.at(-1).type, "error");
    await complete(await submit("q".repeat(limit)));
    assert.equal(element("textarea").maxLength, limit, "thread composer keeps the same limit");
  });
}

for (const progressive of [false, true]) {
  test(`retrieval failures stay out of history and offer a retry (${progressive ? "progressive" : "complete"})`, async () => {
    await mount({ progressive });
    const failed = await submit("Synthetic search failure?");
    const failure = { answer_status: "retrieval_unavailable", answer: "Evidence search failed. Please try again." };
    if (progressive) {
      const stream = await openStream(failed);
      await stream.send({ type: "stage", stage: "accepted", message: "Accepted" });
      await stream.send({ type: "stage", stage: "validating_answer", message: "Checked" });
      await stream.send({ type: "complete", result: result(failed, failure) }); await stream.close();
    } else await complete(failed, failure);
    assert.ok(host.querySelector(".turn-error button"));
    assert.equal(host.querySelector(".conversation-turn.is-complete"), null);
    const next = await submit("Another question?");
    assert.deepEqual(next.body.history, []);
    await fail(next);
  });
}

test("retry preserves history even after an earlier failed turn is repaired", async () => {
  await mount();
  const earlier = await submit("Earlier question?"); await fail(earlier);
  const later = await submit("Later question?"); await fail(later);
  assert.deepEqual(later.body.history, []);
  await click(".turn-error button");
  await complete(requests.at(-1), { answer: "Earlier answer after retry." });
  await click(".turn-error button");
  assert.deepEqual(requests.at(-1).body, later.body);
  await complete(requests.at(-1));
});

for (const publicDemo of [true, false]) {
  for (const withPassage of [true, false]) {
    test(`contents citations open a separate reference (${publicDemo ? "public" : "development"}, ${withPassage ? "mixed" : "outline only"})`, async () => {
      await mount({ publicDemo });
      const request = await submit("Describe the book's organization");
      const structure = { kind: "book_structure", source_number: withPassage ? 2 : 1,
        title: "Book structure", citation_label: "Verified contents outline of the loaded archive",
        description: "Section titles, order, and chapter count; not historical claims or page counts." };
      const passage = publicDemo
        ? { kind: "public_locator", source_number: 1, title: "Synthetic chapter",
            citation_label: "Synthetic edition, p. 4", edition: { id: "test", name: "Synthetic edition", locator_kind: "page" },
            locator: { start: "4", end: "4", label: "p. 4" } }
        : { source_number: 1, citation_label: "Synthetic chapter", document: "synthetic.md",
            chapter_title: "Synthetic chapter", chunk_id: "synthetic-1", chunk_ids: ["synthetic-1"], text: "Invented passage." };
      await complete(request, {
        answer: `The contents lists three chapters [Source ${structure.source_number}].`,
        answer_status: "retrieval_authored", answer_strategy_version: "retrieval-authored-outline-v1",
        sources: withPassage ? [passage, structure] : [structure],
        display_groups: withPassage && !publicDemo
          ? [{ source_numbers: [1], text: "Invented passage.", citation_labels: ["Synthetic chapter"] }] : []
      });
      assert.match(host.textContent, /Contents outline/);
      assert.match(host.textContent, /not historical claims or page counts/);
      assert.match(host.textContent, withPassage ? /2 references/ : /1 reference/);
      await click(".inline-citation");
      const anchor = element(".inline-citation").getAttribute("aria-controls");
      const card = document.getElementById(anchor);
      assert.ok(card.open);
      assert.match(card.textContent, /Book structure/);
      assert.ok(card.parentElement.closest("details").open);
      const ids = [...host.querySelectorAll("[id]")].map((node) => node.id);
      assert.equal(new Set(ids).size, ids.length, "source anchors are unique within the answer");
    });
  }
}
