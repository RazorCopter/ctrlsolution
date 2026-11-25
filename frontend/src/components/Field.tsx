import { useId, type ReactElement, type ReactNode } from "react";
import { cloneElement } from "react";

import { HelpDot } from "@/components/Hint";
import { cn } from "@/lib/utils";

export interface FieldA11y {
  id: string;
  "aria-describedby"?: string;
  "aria-invalid"?: boolean;
}

interface FieldProps {
  label: string;
  required?: boolean;
  error?: string;
  /** Aiuto breve sotto il campo. */
  description?: ReactNode;
  /** Spiegazione estesa, in tooltip accanto all'etichetta. */
  help?: ReactNode;
  className?: string;
  /** Un controllo nativo (riceve id/aria) oppure una funzione che li riceve (per i wrapper). */
  children: ReactElement<Partial<FieldA11y>> | ((a11y: FieldA11y) => ReactNode);
}

/** Etichetta + controllo + errore, collegati per accessibilità. */
export function Field({
  label,
  required,
  error,
  description,
  help,
  className,
  children,
}: FieldProps) {
  const id = useId();
  const messageId = `${id}-msg`;
  const a11y: FieldA11y = {
    id,
    "aria-describedby": error || description ? messageId : undefined,
    "aria-invalid": error ? true : undefined,
  };
  return (
    <div className={cn("space-y-1.5", className)}>
      <div className="flex items-center gap-1">
        <label htmlFor={id} className="text-sm font-medium text-foreground">
          {label}
          {required && (
            <span className="ml-0.5 text-danger" aria-hidden>
              *
            </span>
          )}
        </label>
        {help && <HelpDot label={label}>{help}</HelpDot>}
      </div>
      {typeof children === "function" ? children(a11y) : cloneElement(children, a11y)}
      {error ? (
        <p id={messageId} role="alert" className="text-xs text-danger">
          {error}
        </p>
      ) : (
        description && (
          <p id={messageId} className="text-xs text-muted-foreground">
            {description}
          </p>
        )
      )}
    </div>
  );
}
