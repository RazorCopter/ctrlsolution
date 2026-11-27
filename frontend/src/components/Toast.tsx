import * as ToastPrimitive from "@radix-ui/react-toast";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";
import { createContext, useCallback, useContext, useState, type ReactNode } from "react";

import { cn } from "@/lib/utils";

export type ToastTone = "ok" | "danger" | "info";

export interface ToastInput {
  title: string;
  description?: string;
  tone?: ToastTone;
  duration?: number;
}

interface ToastItem extends ToastInput {
  id: number;
  tone: ToastTone;
}

interface ToastContextValue {
  toast: (input: ToastInput) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

const TONE_STYLE: Record<ToastTone, string> = {
  ok: "border-ok/40 bg-card text-foreground",
  danger: "border-danger/40 bg-card text-foreground",
  info: "border-border bg-card text-foreground",
};

const TONE_ICON: Record<ToastTone, typeof CheckCircle2> = {
  ok: CheckCircle2,
  danger: AlertCircle,
  info: Info,
};

const TONE_ICON_COLOR: Record<ToastTone, string> = {
  ok: "text-ok",
  danger: "text-danger",
  info: "text-accent",
};

/** Provider globale per notifiche toast accessibili (@radix-ui/react-toast). */
export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const toast = useCallback((input: ToastInput) => {
    const id = Date.now() + Math.floor(Math.random() * 10_000);
    setItems((prev) => [...prev.slice(-3), { ...input, id, tone: input.tone ?? "info" }]);
  }, []);

  const remove = useCallback((id: number) => {
    setItems((prev) => prev.filter((item) => item.id !== id));
  }, []);

  return (
    <ToastContext.Provider value={{ toast }}>
      <ToastPrimitive.Provider swipeDirection="right" duration={4500}>
        {children}
        {items.map((item) => {
          const Icon = TONE_ICON[item.tone];
          return (
            <ToastPrimitive.Root
              key={item.id}
              duration={item.duration ?? 4500}
              onOpenChange={(open) => {
                if (!open) remove(item.id);
              }}
              className={cn(
                "pointer-events-auto flex items-start gap-3 rounded-xl border p-4 shadow-raised",
                "data-[state=closed]:animate-fade-out data-[state=open]:animate-slide-up",
                TONE_STYLE[item.tone],
              )}
            >
              <Icon
                className={cn("mt-0.5 size-5 shrink-0", TONE_ICON_COLOR[item.tone])}
                aria-hidden
              />
              <div className="min-w-0 flex-1">
                <ToastPrimitive.Title className="text-sm font-semibold text-foreground">
                  {item.title}
                </ToastPrimitive.Title>
                {item.description && (
                  <ToastPrimitive.Description className="mt-0.5 text-xs text-muted-foreground">
                    {item.description}
                  </ToastPrimitive.Description>
                )}
              </div>
              <ToastPrimitive.Close
                aria-label="Chiudi notifica"
                className="rounded p-1 text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
              >
                <X className="size-4" aria-hidden />
              </ToastPrimitive.Close>
            </ToastPrimitive.Root>
          );
        })}
        <ToastPrimitive.Viewport className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-[min(24rem,calc(100vw-2rem))] flex-col gap-2 outline-none" />
      </ToastPrimitive.Provider>
    </ToastContext.Provider>
  );
}

/** Hook sicuro: se usato fuori da `ToastProvider` (es. test isolati) restituisce un no-op. */
export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) return { toast: () => {} };
  return ctx;
}
