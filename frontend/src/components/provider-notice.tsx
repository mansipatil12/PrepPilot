"use client";

import type { Schemas } from "@/lib/api/client";
import { queries, useQuery } from "@/lib/queries";

type ProviderStatus = Schemas["ProviderStatus"];

const LABELS: Record<string, string> = {
  llm: "AI explanations",
  video_search: "Video search",
  questions: "Question generation",
};

/**
 * Tells the student when external services are running on mock data, so placeholder
 * results are never mistaken for real ones (SPEC §2, §14).
 */
export function ProviderNotice() {
  const statuses = useQuery(queries.providers).data as ProviderStatus[] | undefined;
  const mocked = statuses?.filter((s) => s.is_mock) ?? [];
  if (mocked.length === 0) return null;

  return (
    <div role="status" className="border-b bg-warn-bg text-warn">
      <p className="mx-auto w-full max-w-6xl px-4 py-2 text-sm">
        <span className="font-medium">Demo mode:</span>{" "}
        {mocked.map((s) => LABELS[s.kind] ?? s.kind).join(", ")}{" "}
        {mocked.length === 1 ? "is" : "are"} using placeholder data, not real external services.
      </p>
    </div>
  );
}
