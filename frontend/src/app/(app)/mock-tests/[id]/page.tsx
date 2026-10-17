import type { Metadata } from "next";
import { Suspense } from "react";

import { LoadingBlock } from "@/components/common";

import { MockRoute } from "./mock-route";

export const metadata: Metadata = { title: "Mock test" };

export default function MockPage() {
  return (
    <Suspense fallback={<LoadingBlock />}>
      <MockRoute />
    </Suspense>
  );
}
