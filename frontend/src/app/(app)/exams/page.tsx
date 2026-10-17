import type { Metadata } from "next";

import { PageHeader } from "@/components/common";
import { ExamsEditor } from "@/components/exams-editor";

export const metadata: Metadata = { title: "Exams" };

export default function ExamsPage() {
  return (
    <>
      <PageHeader
        title="Exams"
        description="Set the next exam date for each subject. After changing dates, regenerate your plan."
      />
      <ExamsEditor />
    </>
  );
}
