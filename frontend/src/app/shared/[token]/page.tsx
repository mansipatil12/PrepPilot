import type { Metadata } from "next";
import { Suspense } from "react";

import { SharedView } from "./shared-view";

export const metadata: Metadata = { title: "Shared progress", robots: { index: false, follow: false } };

export default function SharedPage() {
  return (
    <main className="mx-auto w-full max-w-2xl flex-1 px-4 py-10">
      <Suspense fallback={<p className="text-muted-foreground">Loading…</p>}>
        <SharedView />
      </Suspense>
    </main>
  );
}
