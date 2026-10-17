import type { Metadata } from "next";

import { HandwrittenView } from "./handwritten-view";

export const metadata: Metadata = { title: "Handwritten notes" };

export default function HandwrittenPage() {
  return <HandwrittenView />;
}
