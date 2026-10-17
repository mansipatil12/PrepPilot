"use client";

import { Check, ChevronRight, X } from "lucide-react";
import { Fragment } from "react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { Schemas } from "@/lib/api/client";
import { cn } from "@/lib/utils";

export type HandwrittenOut = Schemas["HandwrittenOut"];
type Stage = HandwrittenOut["stages"][number];
type Word = HandwrittenOut["words"][number];
type Term = HandwrittenOut["covered_terms"][number];

const STRIP = ["original", "greyscale", "thresholded", "deskewed"] as const;

const CV_STAGE_LABEL: Record<Stage["cv_stage"], string> = {
  acquisition: "Acquisition",
  preprocessing: "Preprocessing",
  feature_extraction: "Feature extraction",
};

function StageImage({ stage }: { stage: Stage }) {
  return (
    // eslint-disable-next-line @next/next/no-img-element -- inline base64 preview, nothing to optimise
    <img
      src={`data:image/png;base64,${stage.image_png_base64}`}
      alt={`${stage.title}: ${stage.explanation}`}
      className="w-full rounded-md border bg-white object-contain"
    />
  );
}

/** "How the machine sees your notes": the photo after each preprocessing step, left to right. */
export function StageStrip({ stages }: { stages: Stage[] }) {
  const shown = STRIP.map((key) => stages.find((s) => s.key === key)).filter((s): s is Stage => !!s);
  return (
    <ol aria-label="How the machine sees your notes" className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
      {shown.map((stage, i) => (
        <li key={stage.key} className="relative flex flex-col gap-2">
          <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
            {CV_STAGE_LABEL[stage.cv_stage]}
          </span>
          <StageImage stage={stage} />
          <h3 className="text-sm font-medium">{stage.title}</h3>
          <p className="text-xs text-muted-foreground">{stage.explanation}</p>
          {i < shown.length - 1 && (
            <ChevronRight
              aria-hidden
              className="absolute -right-3 top-1/3 hidden size-4 text-muted-foreground lg:block"
            />
          )}
        </li>
      ))}
    </ol>
  );
}

/** The recognised text, line by line, with words the OCR engine was unsure about highlighted. */
export function RecognisedText({ words, threshold }: { words: Word[]; threshold: number }) {
  if (!words.length) return <p className="text-sm text-muted-foreground">No words were recognised in this photo.</p>;
  const lines = new Map<number, Word[]>();
  for (const w of words) lines.set(w.line, [...(lines.get(w.line) ?? []), w]);
  const unsure = words.filter((w) => w.low_confidence).length;
  return (
    <div className="flex flex-col gap-2">
      <div aria-label="Recognised text" className="rounded-md border bg-muted/30 p-3 font-mono text-sm leading-7">
        {[...lines.entries()]
          .sort(([a], [b]) => a - b)
          .map(([n, ws]) => (
            <p key={n}>
              {ws.map((w, i) => (
                <Fragment key={i}>
                  {i > 0 && " "}
                  {w.low_confidence ? (
                    <mark
                      title={`Confidence ${Math.round(w.confidence)}%`}
                      className="rounded bg-amber-200 px-0.5 text-amber-950 dark:bg-amber-800 dark:text-amber-50"
                    >
                      {w.text}
                      <span className="sr-only"> (unsure, {Math.round(w.confidence)}% confidence)</span>
                    </mark>
                  ) : (
                    <span title={`Confidence ${Math.round(w.confidence)}%`}>{w.text}</span>
                  )}
                </Fragment>
              ))}
            </p>
          ))}
      </div>
      <p className="text-xs text-muted-foreground">
        {unsure === 0
          ? "The machine was confident about every word."
          : `${unsure} highlighted word${unsure === 1 ? "" : "s"} had less than ${threshold}% confidence: check them against your page.`}
      </p>
    </div>
  );
}

function TermChip({ term, covered }: { term: Term; covered: boolean }) {
  const detail = covered
    ? `Found as "${term.matched_text}" (${Math.round(term.score * 100)}% similar). From: ${term.source}`
    : `Not found (closest match ${Math.round(term.score * 100)}% similar). From: ${term.source}`;
  return (
    <li>
      <Badge
        title={detail}
        className={cn(
          "h-auto gap-1 py-0.5",
          covered
            ? "bg-emerald-100 text-emerald-900 dark:bg-emerald-950 dark:text-emerald-200"
            : "bg-red-100 text-red-900 dark:bg-red-950 dark:text-red-200",
        )}
      >
        {covered ? <Check aria-hidden className="size-3" /> : <X aria-hidden className="size-3" />}
        {term.term}
        <span className="sr-only">{covered ? " (covered)" : " (missing)"}</span>
      </Badge>
    </li>
  );
}

export function TermCoverage({ result }: { result: HandwrittenOut }) {
  if (result.terms_from === "none") {
    return (
      <p className="text-sm text-muted-foreground">
        Pick a topic or type some key terms to check which ones your notes cover.
      </p>
    );
  }
  const total = result.covered_terms.length + result.missing_terms.length;
  const from =
    result.terms_from === "typed" ? "the terms you typed" : `the topic${result.topic ? ` “${result.topic.name}”` : ""}`;
  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm">
        You covered <strong>{result.covered_terms.length}</strong> of {total} key terms from {from}.
      </p>
      {result.covered_terms.length > 0 && (
        <section>
          <h3 className="mb-1 text-sm font-medium">Covered</h3>
          <ul aria-label="Covered terms" className="flex flex-wrap gap-1.5">
            {result.covered_terms.map((t) => (
              <TermChip key={t.term} term={t} covered />
            ))}
          </ul>
        </section>
      )}
      {result.missing_terms.length > 0 && (
        <section>
          <h3 className="mb-1 text-sm font-medium">Missing: add these to your notes</h3>
          <ul aria-label="Missing terms" className="flex flex-wrap gap-1.5">
            {result.missing_terms.map((t) => (
              <TermChip key={t.term} term={t} covered={false} />
            ))}
          </ul>
        </section>
      )}
      <p className="text-xs text-muted-foreground">
        Fuzzy matching: a term counts as covered when some recognised words are at least{" "}
        {Math.round(result.match_threshold * 100)}% similar, so small OCR mistakes don&apos;t hide it.
      </p>
    </div>
  );
}

export function HandwrittenResult({ result }: { result: HandwrittenOut }) {
  const words = result.stages.find((s) => s.key === "words");
  return (
    <div className="flex flex-col gap-6">
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>How the machine sees your notes</h2>
          </CardTitle>
          <CardDescription>
            Each step turns your photo into something simpler for the computer to read.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <StageStrip stages={result.stages} />
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Feature extraction and recognition</h2>
            </CardTitle>
            <CardDescription>
              {result.engine} · average confidence{" "}
              {result.mean_confidence == null ? "n/a" : `${Math.round(result.mean_confidence)}%`} · rotated{" "}
              {result.skew_angle_degrees > 0 ? "+" : ""}
              {result.skew_angle_degrees}°
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            {words && <StageImage stage={words} />}
            <RecognisedText words={result.words} threshold={result.low_confidence_threshold} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>
              <h2>Analysis: key terms</h2>
            </CardTitle>
            <CardDescription>Which important words of the topic appear in your notes.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <TermCoverage result={result} />
            <ul className="flex flex-col gap-1 text-xs text-muted-foreground">
              {result.labels.map((l) => (
                <li key={l}>• {l}</li>
              ))}
              {result.stored && <li>• You chose to save this photo; it is now in your Materials and you can delete it there.</li>}
            </ul>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
