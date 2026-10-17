"use client";

import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api/client";
import { percent } from "@/lib/format";
import { useResource } from "@/lib/use-resource";

const SHOWN = 5;

/**
 * Advisory per-topic "chance you'll get the next question right" from the trained model
 * (or the formula when no model is trained). It never changes the plan.
 */
export function NextAnswerCard() {
  const predictions = useResource(() => api.GET("/ml/predictions"));
  const data = predictions.data;
  // Optional extra: if it can't load, the rest of the dashboard carries on without it.
  if (!data || predictions.error) return null;

  const predicted = data.topics
    .filter((t) => t.status === "predicted" && t.probability != null)
    .sort((a, b) => a.probability! - b.probability!);
  const waiting = data.topics.length - predicted.length;
  if (!data.topics.length) return null;
  const model = predicted[0];

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>Chance you&apos;ll get the next question right</h2>
        </CardTitle>
        <CardDescription>{data.note}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-2 text-sm">
        {model && (
          <p className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            Predicted by {model.model_name}
            {model.is_fallback && <Badge variant="outline">Formula fallback: no trained model yet</Badge>}
          </p>
        )}
        {predicted.length ? (
          <ul className="flex flex-col gap-1.5">
            {predicted.slice(0, SHOWN).map((t) => (
              <li key={t.topic_id}>
                <details className="rounded-md border px-2 py-1.5">
                  <summary className="flex cursor-pointer flex-wrap items-baseline justify-between gap-2" title={t.explanation}>
                    <span>
                      <span className="font-medium">{t.topic_name}</span>{" "}
                      <span className="text-muted-foreground">· {t.subject_name}</span>
                    </span>
                    <span className="font-medium tabular-nums">{percent(t.probability)}</span>
                  </summary>
                  <p className="mt-1 text-muted-foreground">{t.explanation}</p>
                </details>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-muted-foreground">Not enough data yet. Take a diagnostic to get predictions.</p>
        )}
        <p className="text-xs text-muted-foreground">
          {predicted.length > SHOWN && `Lowest ${SHOWN} of ${predicted.length} shown. `}
          {waiting > 0 && `${waiting} topic${waiting === 1 ? " has" : "s have"} not enough data yet. `}
          <Link href="/model-lab" className="underline underline-offset-4">
            How the model was tested
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
