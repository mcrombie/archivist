---
name: archivist-answer-investigation
description: Diagnose an incorrect, incomplete, or unexpectedly refused Archivist answer using its request, selected evidence, answer policy, and response presentation. Use for an observed answer problem, not ordinary code tracing or a general retrieval rewrite.
---

# Investigate an Archivist answer

Find where the observed answer diverged from the available evidence. Keep local code findings,
local corpus observations, and verified live-request evidence distinct.

Read the relevant [standing rules](../../../AGENTS.md) and use the
[question's round trip](../../../docs/architecture/system_overview.md#follow-one-submitted-question)
to locate the active path. The workflow is self-contained within this repository; personal
skills are not prerequisites.

1. Capture the actual question, relevant conversation history, visible failure, and available
   request/source records. Establish the exposure profile, answer strategy, reader mode,
   delivery choice, policy, and corpus/deployment identity where evidence permits. Name missing
   information instead of assuming the current checkout produced the observed answer.
2. Trace the smallest relevant boundary using these owners:

   | Boundary | Start here |
   | --- | --- |
   | Accepted request and public/development routing | [request models](../../../backend/src/archivist/api/request_models.py), [server entry](../../../backend/src/archivist/api/web_api.py) |
   | Selected answering path and resolved follow-up | [answer service](../../../backend/src/archivist/services/web_project.py), [conversation context](../../../backend/src/archivist/services/conversation_context.py) |
   | Retrieved passages, evidence selection, and author input | [retrieved workflow](../../../backend/src/archivist/answering/retrieved_answer_workflow.py), [evidence dossier](../../../backend/src/archivist/answering/evidence_dossier.py), [authored response](../../../backend/src/archivist/answering/authored_response.py) |
   | Browser interpretation and displayed result | [HTTP client](../../../frontend/src/api/client.ts), [turn card](../../../frontend/src/conversation/components/ConversationTurnCard.tsx) |

3. Separate facts stored in the archive from evidence supplied for this request. For questions
   about the whole document, inspect the available inventory or metadata before proposing
   passage-search tuning. A retrieved passage, a valid citation, and support for a claim are
   different observations. Check the actual cited sources when available.
4. Prefer existing permitted records and deterministic local inspection. A screenshot with
   collapsed sources does not establish which text the model saw. Do not manufacture a trace
   by rerunning a paid question. Apply the standing rules for private material, held-out data,
   and external operations to the specific investigation and existing authorization.
5. Report the observed failure, evidence for the likely stage, competing explanations, and
   the smallest useful next check. If a fix is requested, test its observable behavior with
   fresh development or synthetic cases; preserve sealed evaluation records. Distinguish that
   regression result from a claim of general answer-quality improvement.
