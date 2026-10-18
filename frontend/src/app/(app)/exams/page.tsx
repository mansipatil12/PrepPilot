import { redirect } from "next/navigation";

/** Exam dates now live on the study plan. */
export default function ExamsPage() {
  redirect("/planner#exams");
}
