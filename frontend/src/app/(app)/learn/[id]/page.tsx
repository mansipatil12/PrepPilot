import type { Metadata } from "next";
import { Suspense } from "react";

import { LoadingBlock } from "@/components/common";

import { LearnRoute } from "./learn-route";

export const metadata: Metadata = { title: "Learning session" };

export default function LearnPage() {
  return (
    <Suspense fallback={<LoadingBlock />}>
      <LearnRoute />
    </Suspense>
  );
}
