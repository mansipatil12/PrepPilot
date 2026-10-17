"use client";

import { useState } from "react";
import type { FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

/** A one-field "add" form: type a name, press Enter or the button. */
export function InlineAdd({
  label,
  placeholder,
  onAdd,
  maxLength = 200,
}: {
  label: string;
  placeholder: string;
  onAdd: (name: string) => Promise<boolean>;
  maxLength?: number;
}) {
  const [value, setValue] = useState("");
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const name = value.trim();
    if (!name) return;
    setPending(true);
    const ok = await onAdd(name);
    setPending(false);
    if (ok) setValue("");
  }

  return (
    <form onSubmit={submit} className="flex gap-2">
      <Input
        aria-label={label}
        placeholder={placeholder}
        value={value}
        maxLength={maxLength}
        onChange={(e) => setValue(e.target.value)}
        className="max-w-sm"
      />
      <Button type="submit" variant="outline" disabled={pending || !value.trim()}>
        {label}
      </Button>
    </form>
  );
}
