"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import { toast } from "sonner";

import { ErrorBlock, PageHeader, PageSkeleton } from "@/components/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { afterMutation, errorCode, errorMessage } from "@/lib/api/client";
import { queries, useQuery } from "@/lib/queries";

import { HandwrittenResult, type HandwrittenOut } from "./handwritten-result";

const selectClass =
  "h-8 rounded-lg border border-input bg-transparent px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50";

function EthicsNote() {
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>Ethics and privacy</h2>
        </CardTitle>
      </CardHeader>
      <CardContent className="grid gap-3 text-sm sm:grid-cols-3">
        <div>
          <h3 className="font-medium">Your photo stays yours</h3>
          <p className="text-muted-foreground">
            The photo is read in memory and thrown away. It is saved only if you tick &ldquo;Save&rdquo;, and then only to
            your own Materials, where you can delete it.
          </p>
        </div>
        <div>
          <h3 className="font-medium">Only photograph your own notes</h3>
          <p className="text-muted-foreground">
            Cameras capture more than you mean to. Keep faces, names and other people&apos;s work out of the frame, and
            don&apos;t upload notes you don&apos;t have permission to share.
          </p>
        </div>
        <div>
          <h3 className="font-medium">Machines make mistakes</h3>
          <p className="text-muted-foreground">
            The OCR engine learned mostly from printed text, so it reads neat handwriting better than messy or joined-up
            writing. It is less fair to some handwriting styles. Treat a &ldquo;missing&rdquo; term as a prompt to check,
            not a mark.
          </p>
        </div>
      </CardContent>
    </Card>
  );
}

export function HandwrittenView() {
  const syllabus = useQuery(queries.syllabus);
  const [reading, setReading] = useState(false);
  const [result, setResult] = useState<HandwrittenOut | null>(null);
  const [unavailable, setUnavailable] = useState(false);

  async function read(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    if (!form.get("topic_id")) form.delete("topic_id");
    if (!String(form.get("key_terms") ?? "").trim()) form.delete("key_terms");
    form.set("save_photo", form.get("save_photo") ? "true" : "false");
    setReading(true);
    // Multipart upload goes straight through the same-origin /api proxy.
    const res = await fetch("/api/vision/handwritten-notes", { method: "POST", body: form, credentials: "same-origin" });
    // A saved photo becomes one of the student's materials.
    if (form.get("save_photo") === "true") afterMutation(res);
    setReading(false);
    const body = await res.json().catch(() => undefined);
    if (!res.ok) {
      if (errorCode(body) === "ocr_unavailable") setUnavailable(true);
      toast.error(errorMessage(body));
      return;
    }
    setResult(body as HandwrittenOut);
  }

  if (syllabus.loading && !syllabus.data) return <PageSkeleton title="Read my handwritten notes" />;
  if (syllabus.error) return <ErrorBlock message={syllabus.error} onRetry={syllabus.reload} />;
  const subjects = syllabus.data?.subjects ?? [];

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Read my handwritten notes"
        description="Photograph a handwritten summary. The app reads it with computer vision and shows which key terms of the topic you covered."
      />
      <Card>
        <CardContent className="pt-4">
          <form onSubmit={read} className="flex flex-col gap-3">
            <div className="flex flex-wrap items-end gap-3">
              <label className="flex flex-col gap-1 text-sm">
                Photo of your notes
                <Input name="image" type="file" accept="image/jpeg,image/png" required className="max-w-xs" />
              </label>
              <label className="flex flex-col gap-1 text-sm">
                Topic
                <select name="topic_id" className={selectClass} defaultValue="">
                  <option value="">No topic</option>
                  {subjects.map((s) => (
                    <optgroup key={s.id} label={s.name}>
                      {s.chapters
                        .flatMap((c) => c.topics)
                        .map((t) => (
                          <option key={t.id} value={t.id}>
                            {t.name}
                          </option>
                        ))}
                    </optgroup>
                  ))}
                </select>
              </label>
            </div>
            <label className="flex flex-col gap-1 text-sm">
              Key terms to check (optional, separated by commas; used instead of the topic&apos;s terms)
              <Textarea name="key_terms" maxLength={4000} rows={2} placeholder="e.g. inertia, momentum, friction" />
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" name="save_photo" />
              Save this photo and its text to my Materials (off by default)
            </label>
            <div>
              <Button type="submit" disabled={reading}>
                {reading ? "Reading your notes…" : "Read my notes"}
              </Button>
            </div>
          </form>
          <p className="mt-2 text-xs text-muted-foreground">
            JPEG or PNG, up to 10 MB. Neat, separated letters on plain or lined paper work best; hold the camera straight
            above the page in good light.
          </p>
          {unavailable && (
            <p role="alert" className="mt-2 text-sm text-destructive">
              Text recognition isn&apos;t installed on this server, so photos can&apos;t be read right now.
            </p>
          )}
        </CardContent>
      </Card>

      {result && <HandwrittenResult result={result} />}
      <EthicsNote />
    </div>
  );
}
