/**
 * Plain language: Remember whether the optional product tour is open and whether
 * the reader has acknowledged the explanation beside an answer's sources.
 * Replaying the tour leaves saved progress alone; source-tip actions are saved.
 *
 * Technical role: Group React onboarding state, replay handlers, and the invoking
 * element ref. Use onboarding.ts for storage and state transitions; leave dialog
 * rendering, focus movement, and coordination with other features to the callers.
 */
import { useRef, useState } from "react";
import {
  completeOnboarding,
  markSourcesTipSeen,
  markSourcesTipSkipped,
  persistOnboardingState,
  shouldShowSourcesTip,
  skipOnboarding,
  storedOnboardingState
} from "./onboarding";
import type { OnboardingState } from "./onboarding";

export function useOnboarding() {
  const [onboardingState, setOnboardingState] = useState<OnboardingState>(
    storedOnboardingState
  );
  // A first visit is no longer interrupted. "How Archivist works" opens the same
  // tour on request.
  const [onboardingOpen, setOnboardingOpen] = useState(false);
  const [onboardingReplay, setOnboardingReplay] = useState(false);
  const onboardingInvokerRef = useRef<HTMLElement | null>(null);

  function persistNextOnboardingState(nextState: OnboardingState) {
    const persisted = persistOnboardingState(nextState);
    setOnboardingState(persisted);
  }

  function startOnboardingReplay(invoker: HTMLElement) {
    onboardingInvokerRef.current = invoker;
    setOnboardingReplay(true);
    setOnboardingOpen(true);
  }

  function completeOnboardingTour() {
    if (!onboardingReplay) {
      persistNextOnboardingState(completeOnboarding(onboardingState));
    }
    setOnboardingOpen(false);
    setOnboardingReplay(false);
  }

  function skipOnboardingTour() {
    if (!onboardingReplay) {
      persistNextOnboardingState(skipOnboarding(onboardingState));
    }
    setOnboardingOpen(false);
    setOnboardingReplay(false);
  }

  function markOnboardingSourcesTipSeen() {
    persistNextOnboardingState(markSourcesTipSeen(onboardingState));
  }

  function skipOnboardingSourcesTip() {
    persistNextOnboardingState(markSourcesTipSkipped(onboardingState));
  }

  return {
    onboardingOpen,
    onboardingReplay,
    onboardingInvokerRef,
    startOnboardingReplay,
    completeOnboardingTour,
    skipOnboardingTour,
    markOnboardingSourcesTipSeen,
    skipOnboardingSourcesTip,
    sourcesTipPending: shouldShowSourcesTip(onboardingState)
  };
}
