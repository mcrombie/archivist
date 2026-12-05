/**
 * Plain language: Remember whether the reader wants a complete answer or progress
 * updates, and format the waiting time displayed during a progressive response.
 *
 * Technical role: Define delivery choices, safely read/write the localStorage
 * preference when progressive delivery is available, and format elapsed time.
 * Network stream decoding lives in api/ndjson.ts, separate from these UI helpers.
 */
export type ResponseDelivery = "complete" | "progressive";

export const DEFAULT_RESPONSE_DELIVERY: ResponseDelivery = "complete";
export const RESPONSE_DELIVERY_STORAGE_KEY = "archivist.answer-delivery.v1";

type DeliveryStorage = Pick<Storage, "getItem" | "setItem">;

function browserStorage(): DeliveryStorage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

export function isResponseDelivery(value: unknown): value is ResponseDelivery {
  return value === "complete" || value === "progressive";
}

export function storedResponseDelivery(
  progressiveAvailable: boolean,
  storage: DeliveryStorage | null = browserStorage()
): ResponseDelivery {
  if (!progressiveAvailable || !storage) return DEFAULT_RESPONSE_DELIVERY;
  try {
    const stored = storage.getItem(RESPONSE_DELIVERY_STORAGE_KEY);
    return isResponseDelivery(stored) ? stored : DEFAULT_RESPONSE_DELIVERY;
  } catch {
    return DEFAULT_RESPONSE_DELIVERY;
  }
}

export function persistResponseDelivery(
  delivery: ResponseDelivery,
  progressiveAvailable: boolean,
  storage: DeliveryStorage | null = browserStorage()
) {
  if (!progressiveAvailable || !storage || !isResponseDelivery(delivery)) return;
  try {
    storage.setItem(RESPONSE_DELIVERY_STORAGE_KEY, delivery);
  } catch {
    // The selected delivery still applies to this page when storage is unavailable.
  }
}

export function progressiveElapsedSeconds(startedAtMs: number, observedAtMs: number) {
  if (!Number.isFinite(startedAtMs) || !Number.isFinite(observedAtMs)) return 0;
  return Math.max(0, Math.floor((observedAtMs - startedAtMs) / 1_000));
}

export function formatProgressiveElapsed(elapsedSeconds: number) {
  const bounded = Number.isFinite(elapsedSeconds)
    ? Math.max(0, Math.floor(elapsedSeconds))
    : 0;
  if (bounded < 1) return "just started";
  if (bounded < 60) return `${bounded}s elapsed`;
  const minutes = Math.floor(bounded / 60);
  const seconds = bounded % 60;
  return `${minutes}m ${seconds.toString().padStart(2, "0")}s elapsed`;
}
