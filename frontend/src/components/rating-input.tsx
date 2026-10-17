"use client";

import { cn } from "@/lib/utils";

const LABELS = ["Not at all", "A little", "Somewhat", "Well", "Very well"];

/** 1–5 self-rating as an accessible radio group. */
export function RatingInput({
  value,
  onChange,
  name,
  label,
}: {
  value: number | null | undefined;
  onChange: (value: number) => void;
  name: string;
  label: string;
}) {
  return (
    <fieldset className="flex flex-wrap items-center gap-1">
      <legend className="sr-only">{label}</legend>
      {LABELS.map((text, i) => {
        const v = i + 1;
        const checked = value === v;
        return (
          <label
            key={v}
            title={text}
            className={cn(
              "flex size-8 cursor-pointer items-center justify-center rounded-md border text-sm has-focus-visible:ring-3 has-focus-visible:ring-ring/50",
              checked ? "border-primary bg-primary text-primary-foreground" : "hover:bg-muted",
            )}
          >
            <input
              type="radio"
              name={name}
              value={v}
              checked={checked}
              onChange={() => onChange(v)}
              className="sr-only"
              aria-label={`${v} – ${text}`}
            />
            {v}
          </label>
        );
      })}
    </fieldset>
  );
}
