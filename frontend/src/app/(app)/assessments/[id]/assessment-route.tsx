"use client";

import { useParams } from "next/navigation";

import { ErrorBlock, LoadingBlock } from "@/components/common";
import { api, type Schemas } from "@/lib/api/client";
import { useResource } from "@/lib/use-resource";

import { AssessmentResults } from "./assessment-results";
import { AssessmentRunner } from "./assessment-runner";

type Assessment = Schemas["AssessmentOut"];

export function AssessmentRoute() {
  const { id } = useParams<{ id: string }>();
  const assessment = useResource(() =>
    api.GET("/assessments/{assessment_id}", { params: { path: { assessment_id: id } } }),
  );

  if (assessment.loading && !assessment.data) return <LoadingBlock />;
  if (assessment.error) return <ErrorBlock message={assessment.error} onRetry={assessment.reload} />;
  const data = assessment.data as Assessment;

  return data.status === "submitted" ? (
    <AssessmentResults assessment={data} />
  ) : (
    <AssessmentRunner assessment={data} onSubmitted={(a) => assessment.setData(a)} />
  );
}
