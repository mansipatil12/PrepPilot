import type { Metadata } from "next";

import { PageHeader } from "@/components/common";
import { SyllabusEditor } from "@/components/syllabus/syllabus-editor";

export const metadata: Metadata = { title: "Syllabus" };

export default function SyllabusPage() {
  return (
    <>
      <PageHeader
        title="Syllabus"
        description="Your self-rating and your assessed mastery are shown side by side. Only assessments change mastery."
      />
      <SyllabusEditor />
    </>
  );
}
