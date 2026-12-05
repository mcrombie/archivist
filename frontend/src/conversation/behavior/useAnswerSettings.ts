/**
 * Plain language: Remember the reader's choices for future answers and reset
 * custom overrides when they choose another perspective or start a new thread.
 *
 * Technical role: Group the existing React state and transitions for mode,
 * facets, answer strategy, and delivery. Restore/persist delivery only where
 * progressive answers are available; keep theme and request handling outside.
 */
import { useState } from "react";
import { DEFAULT_ANSWER_STRATEGY } from "../../api/client";
import type { AnswerFacets, AnswerStrategy, ArchivistModeId } from "../../api/client";
import { DEFAULT_ARCHIVIST_MODE, modeDefaultFacets } from "../../modes/modes";
import {
  DEFAULT_RESPONSE_DELIVERY,
  persistResponseDelivery,
  storedResponseDelivery
} from "./answerDelivery";
import type { ResponseDelivery } from "./answerDelivery";

export function useAnswerSettings(progressiveAvailable: boolean) {
  // Perspective is a per-visit advanced setting, so every visit starts in Professional.
  const [archivistModeId, setArchivistModeId] = useState<ArchivistModeId>(DEFAULT_ARCHIVIST_MODE);
  const [facets, setFacets] = useState<AnswerFacets>(() => modeDefaultFacets(DEFAULT_ARCHIVIST_MODE));
  // Per-turn, exactly like the interpretive facets, so a reader can compare the
  // two scopes inside one conversation instead of starting a new thread.
  const [answerStrategy, setAnswerStrategy] = useState<AnswerStrategy>(DEFAULT_ANSWER_STRATEGY);
  const [responseDelivery, setResponseDelivery] = useState<ResponseDelivery>(() => (
    storedResponseDelivery(progressiveAvailable)
  ));

  function changeArchivistMode(nextMode: ArchivistModeId) {
    setArchivistModeId(nextMode);
    setFacets(modeDefaultFacets(nextMode));
  }

  function changeResponseDelivery(nextDelivery: ResponseDelivery) {
    const resolved = progressiveAvailable ? nextDelivery : DEFAULT_RESPONSE_DELIVERY;
    setResponseDelivery(resolved);
    persistResponseDelivery(resolved, progressiveAvailable);
  }

  function resetModeOverrides() {
    setFacets(modeDefaultFacets(archivistModeId));
  }

  return {
    archivistModeId,
    facets,
    setFacets,
    answerStrategy,
    setAnswerStrategy,
    responseDelivery,
    changeArchivistMode,
    changeResponseDelivery,
    resetModeOverrides
  };
}
