/**
 * Plain language: Explain the lens, voice, and worldview options used by the answer settings
 * and turn labels.
 *
 * Technical role: Keep typed UI options, label lookup, summaries, and interpretive-frame
 * detection together. Backend policy and prompts remain server-owned.
 */

import { DEFAULT_ANSWER_FACETS } from "../api/client";
import type {
  AnswerFacets,
  AnswerVoice,
  AnswerWorldview,
  ArchivistModeId,
  HistoriographicalLens
} from "../api/client";
import { archivistMode } from "./modes";

export type FacetOption<T extends string> = {
  value: T;
  label: string;
  description: string;
};

export const LENS_OPTIONS: ReadonlyArray<FacetOption<HistoriographicalLens>> = [
  {
    value: "evidence_first",
    label: "Evidence-first",
    description: "Organizes the answer around the strongest support in the manuscript."
  },
  {
    value: "triumphalist",
    label: "Triumphalist",
    description: "Emphasizes achievement, confidence, expansion, and success."
  },
  {
    value: "tragic",
    label: "Tragic",
    description: "Emphasizes loss, contingency, conflict, and human cost."
  }
];

export const VOICE_OPTIONS: ReadonlyArray<FacetOption<AnswerVoice>> = [
  {
    value: "scholarly",
    label: "Scholarly",
    description: "Uses the measured historical prose of the neutral baseline."
  },
  {
    value: "plainspoken",
    label: "Plainspoken",
    description: "Uses direct, accessible language with minimal ornament."
  },
  {
    value: "romantic",
    label: "Romantic",
    description: "Uses evocative language attentive to atmosphere, character, and drama."
  }
];

export const WORLDVIEW_OPTIONS: ReadonlyArray<FacetOption<AnswerWorldview>> = [
  {
    value: "none",
    label: "None",
    description: "Adds no moral or metaphysical frame beyond the evidence-first baseline."
  },
  {
    value: "pious",
    label: "Pious / providential",
    description: "Attends to faith, providence, duty, and moral consequence."
  },
  {
    value: "secular_humanist",
    label: "Secular humanist",
    description: "Emphasizes human agency, dignity, institutions, and material consequence."
  },
  {
    value: "enlightenment_rationalist",
    label: "Enlightenment rationalist",
    description: "Emphasizes reason, inquiry, reform, and skepticism toward inherited claims."
  }
];

export function facetOption<T extends string>(options: ReadonlyArray<FacetOption<T>>, value: T) {
  return options.find((option) => option.value === value) ?? options[0];
}

export function answerFacetSummary(facets: AnswerFacets) {
  if (
    facets.historiographicalLens === DEFAULT_ANSWER_FACETS.historiographicalLens
    && facets.voice === DEFAULT_ANSWER_FACETS.voice
    && facets.worldview === DEFAULT_ANSWER_FACETS.worldview
  ) {
    return "Neutral baseline";
  }
  return [
    facetOption(LENS_OPTIONS, facets.historiographicalLens).label,
    facetOption(VOICE_OPTIONS, facets.voice).label,
    facetOption(WORLDVIEW_OPTIONS, facets.worldview).label
  ].join(" · ");
}

export function currentPerspectiveCopy(
  modeId: ArchivistModeId,
  facets: AnswerFacets,
  interpretiveOverrides: boolean
) {
  const mode = archivistMode(modeId);
  if (interpretiveOverrides) {
    const lens = facetOption(LENS_OPTIONS, facets.historiographicalLens).label.toLowerCase();
    const voice = facetOption(VOICE_OPTIONS, facets.voice).label.toLowerCase();
    const worldviewOption = facetOption(WORLDVIEW_OPTIONS, facets.worldview);
    const worldview = worldviewOption.value === "none"
      ? "no added worldview"
      : `a ${worldviewOption.label.toLowerCase()} worldview`;
    return `Based on ${mode.label}, whose character remains active, using ${lens} framing, a ${voice} voice, and ${worldview}.`;
  }
  return mode.perspective;
}

export function hasInterpretiveFrame(facets: AnswerFacets) {
  return (
    facets.historiographicalLens
      !== DEFAULT_ANSWER_FACETS.historiographicalLens
    || facets.worldview !== DEFAULT_ANSWER_FACETS.worldview
  );
}
