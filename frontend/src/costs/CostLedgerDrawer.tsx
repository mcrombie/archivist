/**
 * Plain language: Show the development cost ledger and let its user edit the local budget.
 *
 * Technical role: Render supplied usage data, load/save CostSettings through the API client,
 * and ask the parent to refresh the summary after a successful save.
 */

import { getCostSettings, updateCostSettings } from "../api/client";
import type { CostSettings, CostSummary } from "../api/client";
import type { ChatTurn } from "../conversation/behavior/conversationData";
import { errorMessage } from "../shared/errors";
import { AnswerCostList } from "./AnswerCostList";
import { formatCostTimestamp, formatUsd, operationLabel } from "./costDisplay";
import { CostSheet } from "./CostSheet";
import { AlertCircle, ChevronDown, ExternalLink, Loader2, Save } from "lucide-react";
import { useEffect, useState } from "react";
import type { FormEvent } from "react";

const DEFAULT_COST_SETTINGS: CostSettings = {
  monthly_budget_usd: null,
  warning_threshold_percent: 80,
  hard_limit_enabled: false
};

type CostSettingsSaveState = "idle" | "saving" | "success" | "error";

export function CostLedgerDrawer({
  open,
  summary,
  loading,
  error,
  turns,
  onClose,
  onRefresh
}: {
  open: boolean;
  summary: CostSummary | null;
  loading: boolean;
  error: string | null;
  turns: ChatTurn[];
  onClose: () => void;
  onRefresh: () => Promise<void>;
}) {
  const [settings, setSettings] = useState<CostSettings | null>(null);
  const [settingsDraft, setSettingsDraft] = useState<CostSettings>({ ...DEFAULT_COST_SETTINGS });
  const [settingsLoading, setSettingsLoading] = useState(true);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [settingsSaveState, setSettingsSaveState] = useState<CostSettingsSaveState>("idle");
  const [settingsSaveMessage, setSettingsSaveMessage] = useState("");

  async function loadSettings() {
    setSettingsLoading(true);
    setSettingsError(null);
    try {
      const loaded = await getCostSettings();
      setSettings(loaded);
      setSettingsDraft({ ...loaded });
    } catch (loadError) {
      setSettingsError(errorMessage(loadError));
    } finally {
      setSettingsLoading(false);
    }
  }

  useEffect(() => {
    void loadSettings();
  }, []);

  function updateSettingsDraft(next: CostSettings) {
    setSettingsDraft(next);
    setSettingsSaveState("idle");
    setSettingsSaveMessage("");
  }

  async function saveSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSettingsSaveState("saving");
    setSettingsSaveMessage("");
    try {
      const saved = await updateCostSettings({
        ...settingsDraft,
        hard_limit_enabled: settingsDraft.monthly_budget_usd === null
          ? false
          : settingsDraft.hard_limit_enabled
      });
      setSettings(saved);
      setSettingsDraft({ ...saved });
      setSettingsSaveState("success");
      setSettingsSaveMessage("Budget settings saved.");
      await onRefresh();
    } catch (saveError) {
      setSettingsSaveState("error");
      setSettingsSaveMessage(errorMessage(saveError));
    }
  }

  const budget = summary?.budget;
  const budgetPercent = budget?.percent_used;
  const trackingStarted = summary?.tracking_started_at
    ? formatCostTimestamp(summary.tracking_started_at)
    : null;

  return (
    <CostSheet
      id="archivist-cost-ledger"
      open={open}
      eyebrow="Live cost ledger"
      title="Usage & budget"
      closeLabel="Close cost ledger"
      describedBy="cost-ledger-authority-note"
      onClose={onClose}
    >
      {loading && !summary ? (
        <div className="cost-ledger-loading" role="status">
          <Loader2 size={18} className="spin" />
          Reading the local ledger…
        </div>
      ) : null}

      {error ? (
        <div className="cost-ledger-error" role="alert">
          <AlertCircle size={17} />
          <span>{error}</span>
          <button type="button" onClick={() => void onRefresh()}>Try again</button>
        </div>
      ) : null}

      {summary ? (
        <>
          <section className="cost-overview" aria-labelledby="cost-overview-title">
            <div className="cost-section-heading">
              <span>Estimated spend</span>
              <h3 id="cost-overview-title">At a glance</h3>
            </div>
            <dl className="cost-total-grid">
              <div>
                <dt>This conversation</dt>
                <dd>{formatUsd(summary.conversation_usd)}</dd>
              </div>
              <div>
                <dt>This month <small>UTC</small></dt>
                <dd>{formatUsd(summary.month_usd)}</dd>
              </div>
              <div>
                <dt>All time</dt>
                <dd>{formatUsd(summary.all_time_usd)}</dd>
              </div>
            </dl>
            {budget?.monthly_budget_usd !== null ? (
              <div className={`cost-budget-progress${budget?.warning ? " is-warning" : ""}${budget?.exceeded ? " is-exceeded" : ""}`}>
                <div>
                  <span>Local monthly budget</span>
                  <strong>
                    {Math.round(budgetPercent ?? 0)}% of {formatUsd(budget?.monthly_budget_usd ?? 0)}
                  </strong>
                </div>
                <progress max={100} value={Math.min(100, Math.max(0, budgetPercent ?? 0))}>
                  {Math.round(budgetPercent ?? 0)}%
                </progress>
                <small>
                  {budget?.exceeded
                    ? "Budget exceeded"
                    : budget?.remaining_usd !== null
                      ? `${formatUsd(budget?.remaining_usd ?? 0)} remaining`
                      : "Remaining amount unavailable"}
                </small>
              </div>
            ) : (
              <p className="cost-no-budget">No local monthly budget is set.</p>
            )}
          </section>

          {turns.length ? (
            <section className="cost-ledger-section" aria-labelledby="cost-conversation-title">
              <div className="cost-section-heading">
                <span>This conversation</span>
                <h3 id="cost-conversation-title">Answer by answer</h3>
              </div>
              <AnswerCostList turns={turns} reader={false} />
            </section>
          ) : null}

          <section className="cost-ledger-section" aria-labelledby="cost-operations-title">
            <div className="cost-section-heading">
              <span>Where it went</span>
              <h3 id="cost-operations-title">Operation breakdown</h3>
            </div>
            {summary.operations.length ? (
              <dl className="cost-operation-list">
                {summary.operations.map((operation) => (
                  <div key={operation.operation}>
                    <dt>{operationLabel(operation.operation)}</dt>
                    <dd>
                      <span>{operation.calls.toLocaleString()} {operation.calls === 1 ? "call" : "calls"}</span>
                      <span>{operation.tokens.toLocaleString()} tokens</span>
                      <strong>{formatUsd(operation.cost_usd)}</strong>
                    </dd>
                  </div>
                ))}
              </dl>
            ) : <p className="cost-ledger-empty">No priced operations yet.</p>}
          </section>

          <section className="cost-ledger-section" aria-labelledby="cost-events-title">
            <details className="cost-disclosure">
              <summary>
                <span className="cost-section-heading">
                  <span>Latest activity</span>
                  <h3 id="cost-events-title">Recent calls</h3>
                </span>
                <small>{summary.recent_events.length.toLocaleString()} shown</small>
                <ChevronDown size={16} aria-hidden="true" />
              </summary>
              {summary.recent_events.length ? (
                <ol className="cost-event-list">
                  {summary.recent_events.map((costEvent, index) => (
                    <li key={`${costEvent.timestamp}-${costEvent.operation}-${index}`}>
                      <div>
                        <strong>{operationLabel(costEvent.operation)}</strong>
                        <span>{costEvent.model}</span>
                      </div>
                      <div>
                        <strong>{costEvent.cost_usd === null ? "Unpriced" : formatUsd(costEvent.cost_usd)}</strong>
                        <span>{costEvent.tokens.toLocaleString()} tokens · {formatCostTimestamp(costEvent.timestamp)}</span>
                      </div>
                    </li>
                  ))}
                </ol>
              ) : <p className="cost-ledger-empty">No calls recorded yet.</p>}
            </details>
          </section>

          <div className="cost-ledger-provenance">
            <p>
              Totals begin when local tracking was enabled{trackingStarted ? ` (${trackingStarted})` : ""};
              earlier OpenAI spend was not backfilled. Monthly periods use UTC.
            </p>
            <p>
              Pricing {summary.pricing_version || "version unavailable"} · {summary.unpriced_events.toLocaleString()} unpriced {summary.unpriced_events === 1 ? "event" : "events"}.
            </p>
          </div>
        </>
      ) : null}

      <section className="cost-ledger-section cost-settings-section" aria-labelledby="cost-settings-title">
        <div className="cost-section-heading">
          <span>Guardrails</span>
          <h3 id="cost-settings-title">Local budget controls</h3>
        </div>
        <p className="cost-settings-explainer">
          OpenAI project budgets are soft alerts. This local hard stop blocks the next Archivist request
          after the limit is reached; it does not change OpenAI billing controls.
        </p>

        {settingsError ? (
          <div className="cost-settings-message is-error" role="alert">
            <span>{settingsError}</span>
            <button type="button" onClick={() => void loadSettings()}>Reload</button>
          </div>
        ) : null}

        {settingsLoading && !settings ? (
          <div className="cost-ledger-loading" role="status">
            <Loader2 size={16} className="spin" />
            Loading budget settings…
          </div>
        ) : (
          <form className="cost-settings-form" onSubmit={saveSettings}>
            <label>
              <span>Monthly budget (USD)</span>
              <input
                type="number"
                inputMode="decimal"
                min="0.01"
                max="100000"
                step="0.01"
                placeholder="No budget"
                value={settingsDraft.monthly_budget_usd ?? ""}
                disabled={settingsSaveState === "saving"}
                onChange={(event) => {
                  const value = event.currentTarget.value;
                  updateSettingsDraft({
                    ...settingsDraft,
                    monthly_budget_usd: value === "" ? null : Number(value),
                    hard_limit_enabled: value === "" ? false : settingsDraft.hard_limit_enabled
                  });
                }}
              />
            </label>
            <label>
              <span>Warn at</span>
              <span className="cost-percent-input">
                <input
                  type="number"
                  inputMode="numeric"
                  min="1"
                  max="100"
                  step="1"
                  required
                  value={settingsDraft.warning_threshold_percent}
                  disabled={settingsSaveState === "saving"}
                  onChange={(event) => updateSettingsDraft({
                    ...settingsDraft,
                    warning_threshold_percent: Number(event.currentTarget.value)
                  })}
                />
                <i aria-hidden="true">%</i>
              </span>
            </label>
            <label className="cost-hard-stop-toggle">
              <input
                type="checkbox"
                checked={settingsDraft.hard_limit_enabled}
                disabled={settingsDraft.monthly_budget_usd === null || settingsSaveState === "saving"}
                onChange={(event) => updateSettingsDraft({
                  ...settingsDraft,
                  hard_limit_enabled: event.currentTarget.checked
                })}
              />
              <span>
                <strong>Hard stop</strong>
                <small>{settingsDraft.monthly_budget_usd === null ? "Set a budget to enable" : "Block the next request at the limit"}</small>
              </span>
            </label>
            <div className="cost-settings-submit">
              <button type="submit" disabled={settingsSaveState === "saving" || settingsLoading}>
                {settingsSaveState === "saving" ? <Loader2 size={15} className="spin" /> : <Save size={15} />}
                {settingsSaveState === "saving" ? "Saving…" : "Save"}
              </button>
              {settingsSaveMessage ? (
                <span
                  className={settingsSaveState === "error" ? "is-error" : "is-success"}
                  role={settingsSaveState === "error" ? "alert" : "status"}
                >
                  {settingsSaveMessage}
                </span>
              ) : null}
            </div>
          </form>
        )}
      </section>

      <footer className="cost-ledger-footer" id="cost-ledger-authority-note">
        <strong>Local estimate; OpenAI billing is authoritative.</strong>
        <a href="https://platform.openai.com/usage" target="_blank" rel="noreferrer">
          Open OpenAI usage
          <ExternalLink size={14} />
        </a>
      </footer>
    </CostSheet>
  );
}
