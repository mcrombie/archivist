/**
 * Plain language: Display the conversation's Settings panel so a reader can choose
 * a perspective, visual theme, and the answer options enabled for this deployment.
 *
 * Technical role: Render controlled fields from props and report choices through
 * callbacks. Preserve feature gates, accessible IDs, and pending-state rules.
 * The composer supplies the details-element ref so submitting can close the panel;
 * selected values and request handling remain with the page and its hooks.
 */
import type { AnswerFacets, AnswerStrategy, ArchivistModeId } from "../../api/client";
import { THEMES } from "../../appearance/themes";
import type { ThemeId } from "../../appearance/themes";
import {
  LENS_OPTIONS,
  VOICE_OPTIONS,
  WORLDVIEW_OPTIONS,
  answerFacetSummary,
  currentPerspectiveCopy
} from "../../modes/answerFacets";
import { FacetSelect } from "../../modes/FacetSelect";
import { ARCHIVIST_MODES, DEFAULT_ARCHIVIST_MODE, archivistMode, modeHasOverrides } from "../../modes/modes";
import type { ResponseDelivery } from "../behavior/answerDelivery";
import { ChevronDown, CircleHelp, RotateCcw, SlidersHorizontal } from "lucide-react";
import type { RefObject } from "react";

// Lens, voice, and worldview overrides are hidden to keep Settings simple. The controls and their
// request plumbing remain; set this to true to offer them again.
const INTERPRETIVE_OVERRIDES_VISIBLE = false;

export function ConversationSettingsPanel({
  settingsDisclosureRef,
  location,
  archivistModeId,
  appearance,
  facets,
  answerStrategy,
  fullContextAvailable,
  responseDelivery,
  progressiveAvailable,
  pending,
  onModeChange,
  onFacetsChange,
  onAppearanceChange,
  onResetModeDefaults,
  onAnswerStrategyChange,
  onResponseDeliveryChange,
  onOpenOnboarding
}: {
  settingsDisclosureRef: RefObject<HTMLDetailsElement>;
  location: "landing" | "thread";
  archivistModeId: ArchivistModeId;
  appearance: ThemeId;
  facets: AnswerFacets;
  answerStrategy: AnswerStrategy;
  fullContextAvailable: boolean;
  responseDelivery: ResponseDelivery;
  progressiveAvailable: boolean;
  pending: boolean;
  onModeChange: (mode: ArchivistModeId) => void;
  onFacetsChange: (facets: AnswerFacets) => void;
  onAppearanceChange: (appearance: ThemeId) => void;
  onResetModeDefaults: () => void;
  onAnswerStrategyChange: (strategy: AnswerStrategy) => void;
  onResponseDeliveryChange: (delivery: ResponseDelivery) => void;
  onOpenOnboarding: (invoker: HTMLElement) => void;
}) {
  const lensId = `archivist-lens-${location}`;
  const voiceId = `archivist-voice-${location}`;
  const worldviewId = `archivist-worldview-${location}`;
  const facetDescriptionId = `archivist-facet-description-${location}`;
  const scopeDescriptionId = `archivist-scope-description-${location}`;
  const scopeName = `archivist-evidence-scope-${location}`;
  const deliveryDescriptionId = `archivist-delivery-description-${location}`;
  const deliveryName = `archivist-answer-delivery-${location}`;
  const perspectiveName = `archivist-perspective-${location}`;
  const perspectiveDescriptionId = `archivist-perspective-description-${location}`;
  const appearanceId = `archivist-appearance-${location}`;
  const selectedMode = archivistMode(archivistModeId);
  const customMode = modeHasOverrides(archivistModeId, facets);
  const activeModeLabel = customMode ? "Custom" : selectedMode.label;
  const perspectiveCopy = currentPerspectiveCopy(archivistModeId, facets, customMode);
  const currentTheme = THEMES.find((theme) => theme.id === appearance) ?? THEMES[0];
  const evidenceScopeSettings = (
    <fieldset className="chat-evidence-scope" aria-describedby={scopeDescriptionId}>
      <legend>Evidence scope</legend>
      <p id={scopeDescriptionId}>
        Which part of the manuscript Archivist reads before answering. This does not
        change the lens, voice, or worldview.
      </p>
      <div className="chat-evidence-scope-options">
        <label>
          <input
            type="radio"
            name={scopeName}
            value="rag"
            checked={answerStrategy === "rag"}
            disabled={pending}
            onChange={() => onAnswerStrategyChange("rag")}
          />
          <span>
            <strong>Retrieved passages</strong>
            <small>Fast and inexpensive. Builds a rich packet from the most relevant passages.</small>
          </span>
        </label>
        <label
          title={fullContextAvailable
            ? undefined
            : "Not enabled on this deployment"}
        >
          <input
            type="radio"
            name={scopeName}
            value="full_context"
            checked={answerStrategy === "full_context"}
            disabled={pending || !fullContextAvailable}
            onChange={() => onAnswerStrategyChange("full_context")}
          />
          <span>
            <strong>Full book</strong>
            <small>
              Experimental. Slower and more expensive. Gives the model the complete
              searchable manuscript instead of a retrieved excerpt.
            </small>
          </span>
        </label>
      </div>
    </fieldset>
  );
  const deliverySettings = progressiveAvailable ? (
    <fieldset className="chat-answer-delivery" aria-describedby={deliveryDescriptionId}>
      <legend>Answer delivery</legend>
      <p id={deliveryDescriptionId}>
        Choose whether Archivist presents the final answer all at once or shows live progress
        while it is assembled. Direct-evidence turns may also show locally checked manuscript
        claims. This does not change the evidence or interpretation.
      </p>
      <div className="chat-answer-delivery-options">
        <label>
          <input
            type="radio"
            name={deliveryName}
            value="complete"
            checked={responseDelivery === "complete"}
            disabled={pending}
            onChange={() => onResponseDeliveryChange("complete")}
          />
          <span>
            <span><strong>Complete answer</strong><i>Recommended</i></span>
            <small>Wait for every check, then show the final answer at once.</small>
          </span>
        </label>
        <label>
          <input
            type="radio"
            name={deliveryName}
            value="progressive"
            checked={responseDelivery === "progressive"}
            disabled={pending}
            onChange={() => onResponseDeliveryChange("progressive")}
          />
          <span>
            <span><strong>Progressive response</strong><i>Experimental</i></span>
            <small>Show live progress and, when available, checked claims before the final answer.</small>
          </span>
        </label>
      </div>
    </fieldset>
  ) : null;
  const answerSettings = (
    <fieldset className="chat-answer-settings" aria-describedby={facetDescriptionId}>
      <legend>Fine-grained overrides</legend>
      <div className="chat-answer-settings-heading">
        <p id={facetDescriptionId}>
          Override the mode's lens, voice, or worldview for future answers. These controls
          shape interpretation and expression, never the evidence scope.
        </p>
        <span>{answerFacetSummary(facets)}</span>
      </div>
      <div className="chat-facet-grid">
        <FacetSelect
          id={lensId}
          label="Historiographical lens"
          value={facets.historiographicalLens}
          options={LENS_OPTIONS}
          disabled={pending}
          onChange={(historiographicalLens) => onFacetsChange({
            ...facets,
            historiographicalLens
          })}
        />
        <FacetSelect
          id={voiceId}
          label="Voice"
          value={facets.voice}
          options={VOICE_OPTIONS}
          disabled={pending}
          onChange={(voice) => onFacetsChange({ ...facets, voice })}
        />
        <FacetSelect
          id={worldviewId}
          label="Worldview"
          value={facets.worldview}
          options={WORLDVIEW_OPTIONS}
          disabled={pending}
          onChange={(worldview) => onFacetsChange({ ...facets, worldview })}
        />
      </div>
    </fieldset>
  );
  const perspectiveSettings = (
    <fieldset
      className="chat-answer-delivery chat-perspective-settings"
      aria-describedby={perspectiveDescriptionId}
    >
      <legend>Perspective</legend>
      <p id={perspectiveDescriptionId}>
        Changes the voice and emphasis of future answers. Every perspective searches the same
        manuscript and cites the same evidence.
      </p>
      <div className="chat-answer-delivery-options chat-perspective-options">
        {ARCHIVIST_MODES.map((mode) => (
          <label key={mode.id}>
            <input
              type="radio"
              name={perspectiveName}
              value={mode.id}
              checked={archivistModeId === mode.id}
              disabled={pending}
              onChange={() => onModeChange(mode.id)}
            />
            <span>
              <span>
                <strong>{mode.label}</strong>
                {mode.id === DEFAULT_ARCHIVIST_MODE ? <i>Default</i> : null}
              </span>
              <small>{mode.description}</small>
            </span>
          </label>
        ))}
      </div>
    </fieldset>
  );
  const appearanceSettings = (
    <div className="chat-appearance-settings">
      <p>Changes only how Archivist looks. Answers, evidence, and citations stay the same.</p>
      <label htmlFor={appearanceId}>
        <span className={`vibe-swatch vibe-swatch-${appearance}`} aria-hidden="true" />
        <span>
          <strong>{currentTheme.label}</strong>
          <small>{currentTheme.description}</small>
        </span>
        <select
          id={appearanceId}
          value={appearance}
          onChange={(event) => onAppearanceChange(event.target.value as ThemeId)}
        >
          {THEMES.map((theme) => (
            <option key={theme.id} value={theme.id}>{theme.label}</option>
          ))}
        </select>
      </label>
    </div>
  );

  return (
    <details className="chat-answer-settings-disclosure" ref={settingsDisclosureRef}>
      <summary
        data-onboarding-target="settings"
        aria-label={`Settings. Perspective: ${activeModeLabel}; theme: ${currentTheme.label}; ${responseDelivery === "progressive" ? "Progressive response, experimental" : "Complete answer"}`}
      >
        <SlidersHorizontal size={16} aria-hidden="true" />
        <span>
          <strong>Settings</strong>
        </span>
        <ChevronDown size={14} aria-hidden="true" />
      </summary>
      <div className="chat-answer-settings-panel">
        <details className="chat-advanced-interpretive-settings">
          <summary>
            <span>
              <strong>Advanced perspective settings</strong>
              <small>
                {customMode ? `${selectedMode.label} · Custom` : selectedMode.label}
              </small>
            </span>
            <ChevronDown size={15} aria-hidden="true" />
          </summary>
          <div>
            {perspectiveSettings}
            {INTERPRETIVE_OVERRIDES_VISIBLE ? (
              <>
                <div className="chat-mode-context">
                  <p aria-live="polite" aria-atomic="true">{perspectiveCopy}</p>
                </div>
                {archivistModeId === "essential" ? (
                  <div className="chat-mode-context">
                    <strong>Direct cited evidence</strong>
                    <p>
                      Essential returns compiled, cited evidence directly without a
                      prose-generation rewrite. Lens, voice, and worldview are prose settings,
                      so they do not apply in this mode. Choose a generated mode to use them.
                    </p>
                  </div>
                ) : answerSettings}
                <div className="chat-advanced-reset-row">
                  <span>
                    {customMode ? `${selectedMode.label} · Custom` : `${selectedMode.label} defaults`}
                  </span>
                  <button type="button" disabled={!customMode} onClick={onResetModeDefaults}>
                    <RotateCcw size={14} aria-hidden="true" />
                    Reset to mode
                  </button>
                </div>
              </>
            ) : null}
          </div>
        </details>
        <details className="chat-advanced-interpretive-settings">
          <summary>
            <span>
              <strong>Visual theme</strong>
              <small>{currentTheme.label}</small>
            </span>
            <ChevronDown size={15} aria-hidden="true" />
          </summary>
          <div>{appearanceSettings}</div>
        </details>
        {deliverySettings ? (
          <details className="chat-advanced-interpretive-settings chat-advanced-delivery-settings">
            <summary>
              <span>
                <strong>Advanced delivery settings</strong>
                <small>
                  {responseDelivery === "progressive"
                    ? "Progressive response · Experimental"
                    : "Complete answer · Recommended"}
                </small>
              </span>
              <ChevronDown size={15} aria-hidden="true" />
            </summary>
            <div>{deliverySettings}</div>
          </details>
        ) : null}
        {/* With full-book answers disabled there is only one evidence scope, so the choice
            is shown only on deployments that enable them. */}
        {fullContextAvailable ? evidenceScopeSettings : null}
        <button
          type="button"
          className="chat-onboarding-replay"
          onClick={(event) => onOpenOnboarding(event.currentTarget)}
        >
          <CircleHelp size={16} aria-hidden="true" />
          <span>
            <strong>How Archivist works</strong>
            <small>Replay the short product tour</small>
          </span>
        </button>
      </div>
    </details>
  );
}
