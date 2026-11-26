import { FileSpreadsheet, type LucideIcon } from "lucide-react";

import { API_BASE } from "@/lib/api";
import { cn } from "@/lib/utils";

/**
 * Download di un file generato dall'API (es. export Excel). È un normale link con `download`:
 * il browser invia il cookie di sessione e salva il file; nessun blob in memoria.
 */
export function DownloadLink({
  path,
  children,
  className,
  icon: Icon = FileSpreadsheet,
}: {
  path: string;
  children: React.ReactNode;
  className?: string;
  icon?: LucideIcon;
}) {
  return (
    <a
      href={`${API_BASE}${path}`}
      download
      className={cn(
        "inline-flex min-h-9 items-center justify-center gap-2 rounded-md border border-input bg-background px-3 py-2 text-sm font-medium transition-colors hover:bg-muted",
        className,
      )}
    >
      <Icon className="size-4" aria-hidden />
      {children}
    </a>
  );
}
