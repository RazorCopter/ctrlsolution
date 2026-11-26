import * as Tooltip from "@radix-ui/react-tooltip";
import { CircleHelp } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

interface HintProps {
  content: ReactNode;
  children: ReactNode;
  side?: "top" | "bottom" | "left" | "right";
  align?: "start" | "center" | "end";
  /** Distanza dal trigger: va alzata quando il trigger sta dentro una card che non va coperta. */
  offset?: number;
}

/**
 * Tooltip che non copre ciò che descrive né ciò che si sta leggendo:
 *  - si apre a distanza dal trigger (`sideOffset`) e si sposta da solo ai bordi (collision);
 *  - è `pointer-events-none`: non intercetta clic né il passaggio del mouse sul contenuto sotto;
 *  - non è «hoverable», quindi sparisce appena il puntatore lascia il trigger.
 * I testi lunghi (testo integrale dei controlli, note) vanno mostrati inline, non qui.
 * Richiede un `Tooltip.Provider` a monte (è in `main.tsx`).
 */
export function Hint({
  content,
  children,
  side = "top",
  align = "center",
  offset = 10,
}: HintProps) {
  return (
    <Tooltip.Root disableHoverableContent>
      <Tooltip.Trigger asChild>{children}</Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content
          data-testid="hint"
          side={side}
          align={align}
          sideOffset={offset}
          collisionPadding={16}
          avoidCollisions
          className="pointer-events-none z-[100] max-w-[min(20rem,calc(100vw-2rem))] animate-fade-in rounded-lg border border-tooltip-border bg-tooltip px-3 py-2 text-left text-xs font-normal normal-case leading-5 tracking-normal text-tooltip-foreground shadow-raised"
        >
          {content}
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}

/** Punto «?» accanto a un'etichetta, con spiegazione in tooltip. */
export function HelpDot({
  label,
  children,
  side = "right",
  offset,
  className,
}: {
  label: string;
  children: ReactNode;
  side?: HintProps["side"];
  offset?: number;
  className?: string;
}) {
  return (
    <Hint content={children} side={side} offset={offset}>
      <button
        type="button"
        aria-label={`Informazioni su ${label}`}
        className={cn(
          "inline-flex size-5 shrink-0 items-center justify-center rounded-full text-muted-foreground transition-colors hover:text-foreground",
          className,
        )}
      >
        <CircleHelp className="size-4" aria-hidden />
      </button>
    </Hint>
  );
}
