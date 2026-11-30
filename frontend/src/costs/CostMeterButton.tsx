/**
 * Plain language: Show this server's recorded monthly spending and open the local cost ledger.
 *
 * Technical role: Render the supplied CostSummary, loading state, budget indicator, and dialog
 * trigger. Fetching and refreshing the summary remain with the parent.
 */

import type { CostSummary } from "../api/client";
import { formatUsd } from "./costDisplay";
import { AlertCircle, CircleDollarSign } from "lucide-react";
import { useId } from "react";

export function CostMeterButton({
  summary,
  loading,
  open,
  onOpen
}: {
  summary: CostSummary | null;
  loading: boolean;
  open: boolean;
  onOpen: () => void;
}) {
  const tooltipId = useId();
  const budget = summary?.budget;
  const percent = budget?.percent_used;
  const state = budget?.exceeded ? "is-exceeded" : budget?.warning ? "is-warning" : "";
  const status = !summary
    ? loading ? "Loading cost ledger" : "Cost ledger unavailable"
    : budget?.monthly_budget_usd === null
      ? `${formatUsd(summary.month_usd)} this month; no local budget set`
      : `${formatUsd(summary.month_usd)} this month; ${Math.round(percent ?? 0)} percent of local budget`;

  return (
    <span className="cost-meter-anchor">
      <button
        type="button"
        className={`cost-meter ${state}`}
        aria-label={`Open cost ledger. ${status}.`}
        aria-describedby={tooltipId}
        aria-haspopup="dialog"
        aria-expanded={open}
        aria-controls="archivist-cost-ledger"
        onClick={onOpen}
      >
        {budget?.warning || budget?.exceeded
          ? <AlertCircle size={16} aria-hidden="true" />
          : <CircleDollarSign size={16} aria-hidden="true" />}
        <span className="cost-meter-copy">
          <small>This month</small>
          <strong>{summary ? formatUsd(summary.month_usd) : loading ? "Loading…" : "Unavailable"}</strong>
        </span>
        {budget?.monthly_budget_usd !== null && percent !== null && percent !== undefined ? (
          <span className="cost-meter-track" aria-hidden="true">
            <i style={{ width: `${Math.min(100, Math.max(0, percent))}%` }} />
          </span>
        ) : null}
      </button>
      <span role="tooltip" id={tooltipId} className="cost-meter-tooltip">
        Estimated OpenAI spend this month (UTC) for every Archivist request on this server.
        Open it for this conversation, the breakdown, and budget controls.
      </span>
    </span>
  );
}
