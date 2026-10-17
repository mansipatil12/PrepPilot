import type { Metadata } from "next";

import { AssessmentsView } from "./assessments-view";

export const metadata: Metadata = { title: "Diagnostics" };

export default function AssessmentsPage() {
  return <AssessmentsView />;
}
