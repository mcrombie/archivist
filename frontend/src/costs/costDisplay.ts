/**
 * Plain language: Keep currency amounts, dates, and operation names consistent across cost views.
 *
 * Technical role: Format existing values and sum recorded ChatTurn costs. Preserve the
 * distinct reader/ledger precision and UTC timestamp display.
 */

import type { ChatTurn } from "../conversation/behavior/conversationData";

export function formatUsd(value: number) {
  if (value === 0) return "$0.00";
  const absolute = Math.abs(value);
  if (absolute > 0 && absolute < 0.0001) return value < 0 ? "−<$0.0001" : "<$0.0001";
  if (absolute < 0.01) return `$${value.toFixed(4)}`;
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2
  }).format(value);
}

export function formatTurnCost(value: number) {
  if (value > 0 && value < 0.0001) return "<$0.0001";
  return value < 1 ? `$${value.toFixed(4)}` : formatUsd(value);
}

// Readers think in cents, not in the ledger's four-decimal precision.
export function formatReaderUsd(value: number) {
  if (value > 0 && value < 0.01) return "<$0.01";
  return formatUsd(value);
}

export function conversationCostUsd(turns: ChatTurn[]) {
  return turns.reduce((total, turn) => total + (turn.turnCostUsd ?? 0), 0);
}

export function formatCostTimestamp(timestamp: string) {
  const date = new Date(timestamp);
  if (Number.isNaN(date.getTime())) return timestamp;
  return new Intl.DateTimeFormat("en-US", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "UTC"
  }).format(date) + " UTC";
}

export function operationLabel(operation: string) {
  return operation
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (character) => character.toLocaleUpperCase());
}
