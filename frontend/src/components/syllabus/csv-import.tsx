"use client";

import { type FormEvent, useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { afterMutation, errorMessage, type Schemas } from "@/lib/api/client";

type Result = Schemas["CsvImportOut"];
type Problem = { line: number; message: string };

const TEMPLATE = `subject,chapter,topic,difficulty,weightage,estimated_minutes,description
Physics,Units and Measurement,SI units and dimensions,easy,6,60,Base and derived units
Physics,Units and Measurement,Significant figures and errors,medium,5,45,
Physics,Kinematics,Motion in a straight line,medium,8,90,
Maths,Sets and Functions,Sets,easy,4,60,
`;

function downloadTemplate() {
  const url = URL.createObjectURL(new Blob([TEMPLATE], { type: "text/csv" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "syllabus-template.csv";
  link.click();
  URL.revokeObjectURL(url);
}

/** Build the syllabus from a CSV file: one topic per row. All-or-nothing, with line-numbered errors. */
export function CsvImport({ onImported }: { onImported: () => void | Promise<void> }) {
  const [busy, setBusy] = useState(false);
  const [problems, setProblems] = useState<Problem[]>([]);
  const [message, setMessage] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const body = new FormData(form);
    body.set("estimate_weightage", body.get("estimate_weightage") ? "true" : "false"); // unchecked boxes aren't sent
    setBusy(true);
    setProblems([]);
    setMessage(null);
    // Multipart upload goes straight through the same-origin /api proxy.
    const res = await fetch("/api/syllabus/import-csv", { method: "POST", body, credentials: "same-origin" });
    afterMutation(res);
    setBusy(false);
    const json = await res.json().catch(() => undefined);
    if (!res.ok) {
      setMessage(errorMessage(json));
      const details = json?.error?.details;
      if (Array.isArray(details)) setProblems(details as Problem[]);
      return;
    }
    const r = json as Result;
    const parts = [`${r.topics_created} topic${r.topics_created === 1 ? "" : "s"}`];
    if (r.subjects_created) parts.push(`${r.subjects_created} subject${r.subjects_created === 1 ? "" : "s"}`);
    if (r.chapters_created) parts.push(`${r.chapters_created} chapter${r.chapters_created === 1 ? "" : "s"}`);
    toast.success(
      `Added ${parts.join(", ")}` + (r.topics_skipped ? ` (${r.topics_skipped} already there, skipped)` : ""),
    );
    if (r.weightage_estimated) {
      toast.info(
        r.weightage_method === "ai"
          ? `Estimated the weightage of ${r.weightage_estimated} topics with AI. These are rough: check and edit them.`
          : `Weightage of ${r.weightage_estimated} topics was split evenly across chapters${
              r.weightage_method === "mixed" ? " (AI only worked for some subjects)" : " (AI wasn't available)"
            }. Edit them if you know the real numbers.`,
      );
    }
    form.reset();
    await onImported();
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <p className="text-sm text-muted-foreground">
        One topic per row. Required columns: <strong>subject</strong>, <strong>chapter</strong>, <strong>topic</strong>.
        Optional: difficulty (1-3 or easy/medium/hard), weightage (% of marks), estimated_minutes, description. Leave
        subject or chapter blank to repeat the row above.
      </p>
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium">CSV file</span>
          <input
            type="file"
            name="file"
            accept=".csv,text/csv"
            required
            className="text-sm file:mr-3 file:rounded-md file:border file:bg-muted file:px-3 file:py-1.5"
          />
        </label>
        <Button type="submit" disabled={busy} className="self-end">
          {busy ? "Importing (estimating weightage can take a minute)…" : "Import CSV"}
        </Button>
        <Button type="button" variant="outline" onClick={downloadTemplate} className="self-end">
          Download template
        </Button>
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" name="estimate_weightage" value="true" defaultChecked />
        Estimate exam weightage for topics that don&apos;t have one (AI, per chapter; can take a minute)
      </label>
      {message && (
        <div role="alert" className="rounded-md border border-destructive/50 p-3 text-sm">
          <p className="font-medium">{problems.length ? "Nothing was imported. Fix these and try again:" : message}</p>
          {problems.length > 0 && (
            <ul className="mt-1 list-disc pl-5">
              {problems.map((p, i) => (
                <li key={`${p.line}-${i}`}>
                  Line {p.line}: {p.message}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </form>
  );
}
