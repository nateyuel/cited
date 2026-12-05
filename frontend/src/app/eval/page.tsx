import type { Metadata } from "next";

import { EvalView } from "@/components/eval-view";
import report from "@/data/eval-report.json";
import type { Report } from "@/lib/eval";

export const metadata: Metadata = { title: "Evaluation · Cited" };

export default function EvalPage() {
  // The backend's tests keep this file in step with the saved runs.
  return <EvalView report={report as Report} />;
}
