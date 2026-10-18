import { redirect } from "next/navigation";

/** Analytics now lives on the dashboard. */
export default function AnalyticsPage() {
  redirect("/dashboard#analysis");
}
