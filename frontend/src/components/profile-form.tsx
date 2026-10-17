"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, errorMessage, type Schemas } from "@/lib/api/client";

type Profile = Schemas["ProfileOut"];

const LANGUAGES = [
  ["en", "English"],
  ["hi", "Hindi"],
  ["mr", "Marathi"],
  ["ta", "Tamil"],
  ["te", "Telugu"],
  ["bn", "Bengali"],
  ["es", "Spanish"],
  ["fr", "French"],
] as const;

const selectClass =
  "h-8 rounded-lg border border-input bg-transparent px-2.5 text-sm outline-none focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50";

/** Creates the profile if it doesn't exist yet, otherwise updates it. */
export function ProfileForm({
  profile,
  submitLabel = "Save",
  onSaved,
}: {
  profile: Profile | null | undefined;
  submitLabel?: string;
  onSaved?: () => void;
}) {
  const [pending, setPending] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (key: string) => String(form.get(key) ?? "").trim() || null;
    const body = {
      academic_level: text("academic_level"),
      board: text("board"),
      exam_type: text("exam_type"),
      preferred_language: String(form.get("preferred_language")),
      timezone: profile?.timezone ?? Intl.DateTimeFormat().resolvedOptions().timeZone ?? "UTC",
    };
    setPending(true);
    const res = profile
      ? await api.PATCH("/students/me", { body })
      : await api.POST("/students", { body });
    setPending(false);
    if (res.error) {
      toast.error(errorMessage(res.error));
      return;
    }
    onSaved?.();
  }

  return (
    <form onSubmit={onSubmit} className="flex max-w-xl flex-col gap-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-2">
          <Label htmlFor="academic_level">Academic level</Label>
          <Input id="academic_level" name="academic_level" placeholder="e.g. Class 11" defaultValue={profile?.academic_level ?? ""} maxLength={100} />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="board">Board or university</Label>
          <Input id="board" name="board" placeholder="e.g. CBSE" defaultValue={profile?.board ?? ""} maxLength={100} />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="exam_type">Exam</Label>
          <Input id="exam_type" name="exam_type" placeholder="e.g. Half-yearly exams" defaultValue={profile?.exam_type ?? ""} maxLength={100} />
        </div>
        <div className="flex flex-col gap-2">
          <Label htmlFor="preferred_language">Language for learning resources</Label>
          <select id="preferred_language" name="preferred_language" defaultValue={profile?.preferred_language ?? "en"} className={selectClass}>
            {LANGUAGES.map(([code, name]) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
          </select>
        </div>
      </div>
      <div>
        <Button type="submit" disabled={pending}>
          {pending ? "Saving…" : submitLabel}
        </Button>
      </div>
    </form>
  );
}
