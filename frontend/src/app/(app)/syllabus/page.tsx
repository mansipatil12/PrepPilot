import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/common";
import { SyllabusEditor } from "@/components/syllabus/syllabus-editor";
import { buttonVariants } from "@/components/ui/button";

export const metadata: Metadata = { title: "Syllabus" };

export default function SyllabusPage() {
  return (
    <>
      <PageHeader
        title="Syllabus"
        description="Your self-rating and your assessed mastery are shown side by side. Only assessments change mastery."
        actions={
          <Link href="/syllabus/graph" className={buttonVariants({ variant: "outline" })}>
            How topics connect
          </Link>
        }
      />
      <SyllabusEditor />
    </>
  );
}
