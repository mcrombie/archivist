/**
 * Plain language: Display one dropdown for an answer option, such as voice or worldview.
 *
 * Technical role: Render a typed controlled select using FacetOption labels and descriptions;
 * report the selected value through the parent callback.
 */

import { facetOption } from "./answerFacets";
import type { FacetOption } from "./answerFacets";
import { ChevronDown } from "lucide-react";

export function FacetSelect<T extends string>({
  id,
  label,
  value,
  options,
  disabled,
  onChange
}: {
  id: string;
  label: string;
  value: T;
  options: ReadonlyArray<FacetOption<T>>;
  disabled: boolean;
  onChange: (value: T) => void;
}) {
  const selected = facetOption(options, value);
  return (
    <div className="chat-facet-control">
      <label htmlFor={id}>{label}</label>
      <div>
        <select
          id={id}
          value={value}
          disabled={disabled}
          title={selected.description}
          onChange={(event) => onChange(event.target.value as T)}
        >
          {options.map((option) => (
            <option key={option.value} value={option.value}>{option.label}</option>
          ))}
        </select>
        <ChevronDown size={14} aria-hidden="true" />
      </div>
    </div>
  );
}
