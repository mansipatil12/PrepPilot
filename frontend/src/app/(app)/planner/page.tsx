import type { Metadata } from "next";

import { PlannerView } from "./planner-view";

export const metadata: Metadata = { title: "Study plan" };

export default function PlannerPage() {
  return <PlannerView />;
}
