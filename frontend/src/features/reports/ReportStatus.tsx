import { TONE_CLASSES } from "@/lib/sessions";
import { cn } from "@/lib/utils";

import { STATUS_META } from "./lib";
import type { ReportStatus } from "./types";

/** Stato del rendering: simbolo + testo + colore. */
export function ReportStatusBadge({ status }: { status: ReportStatus }) {
  const meta = STATUS_META[status];
  return (
    <span
      data-testid="report-status"
      data-status={status}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium",
        TONE_CLASSES[meta.tone],
      )}
    >
      <span aria-hidden>{meta.symbol}</span>
      {meta.label}
    </span>
  );
}
