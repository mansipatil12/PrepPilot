import { redirect } from "next/navigation";

/** The weekly review now lives on the dashboard. */
export default function WeeklyPage() {
  redirect("/dashboard#week");
}
