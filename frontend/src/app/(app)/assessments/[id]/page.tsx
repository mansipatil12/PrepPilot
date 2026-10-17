import type { Metadata } from "next";
import { Suspense } from "react";

import { LoadingBlock } from "@/components/common";

import { AssessmentRoute } from "./assessment-route";

export const metadata: Metadata = { title: "Diagnostic" };

export default function AssessmentPage() {
  // The id is only known at request time, so read it behind a Suspense boundary.
  return (
    <Suspense fallback={<LoadingBlock />}>
      <AssessmentRoute />
    </Suspense>
  );
}
