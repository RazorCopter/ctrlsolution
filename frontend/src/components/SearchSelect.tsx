import { Check, ChevronsUpDown, X } from "lucide-react";
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent } from "react";

import { cn } from "@/lib/utils";

export interface SearchOption {
  value: string;
  label: string;
  /** Raggruppamento (es. «Interno» / «Fornitore»): mostrato come intestazione. */
  group?: string;
  description?: string;
}

interface CommonProps {
  options: SearchOption[];
  id?: string;
  placeholder?: string;
  emptyLabel?: string;
  invalid?: boolean;
  disabled?: boolean;
  "aria-describedby"?: string;
  "aria-invalid"?: boolean;
}

type SearchSelectProps =
  | (CommonProps & {
      multiple?: false;
      value: string;
      onChange: (value: string) => void;
      clearable?: boolean;
    })
  | (CommonProps & { multiple: true; value: string[]; onChange: (value: string[]) => void });

const norm = (text: string) => text.toLocaleLowerCase("it").normalize("NFD").replace(/\p{M}/gu, "");

/**
 * Selezione con ricerca (per liste lunghe come gli Uffici Change, ~270 voci).
 * Pattern combobox/listbox ARIA; con `multiple` le voci scelte diventano chip rimovibili.
 * L'elenco si apre sotto il campo, in flusso z-indexato, senza coprire altri campi del form.
 */
export function SearchSelect(props: SearchSelectProps) {
  const { options, placeholder, emptyLabel = "Nessun risultato", disabled } = props;
  const generatedId = useId();
  const id = props.id ?? generatedId;
  const listId = `${id}-list`;
  const root = useRef<HTMLDivElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);

  const selected = props.multiple ? props.value : props.value ? [props.value] : [];
  const byValue = useMemo(() => new Map(options.map((o) => [o.value, o])), [options]);
  const filtered = useMemo(() => {
    const needle = norm(query.trim());
    return needle
      ? options.filter((o) =>
          norm(`${o.label} ${o.group ?? ""} ${o.description ?? ""}`).includes(needle),
        )
      : options;
  }, [options, query]);

  useEffect(() => setActive(0), [query, open]);
  useEffect(() => {
    if (!open) return;
    const close = (event: MouseEvent) => {
      if (!root.current?.contains(event.target as Node)) {
        setOpen(false);
        setQuery("");
      }
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  function choose(option: SearchOption) {
    if (props.multiple) {
      const next = props.value.includes(option.value)
        ? props.value.filter((v) => v !== option.value)
        : [...props.value, option.value];
      props.onChange(next);
      input.current?.focus();
    } else {
      props.onChange(option.value);
      setOpen(false);
      setQuery("");
    }
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setOpen(true);
      setActive((index) => Math.min(index + 1, filtered.length - 1));
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((index) => Math.max(index - 1, 0));
    } else if (event.key === "Enter" && open) {
      event.preventDefault();
      const option = filtered[active];
      if (option) choose(option);
    } else if (event.key === "Escape" && open) {
      event.stopPropagation();
      setOpen(false);
      setQuery("");
    } else if (event.key === "Backspace" && props.multiple && !query && props.value.length) {
      props.onChange(props.value.slice(0, -1));
    }
  }

  const singleLabel = !props.multiple && props.value ? byValue.get(props.value)?.label : undefined;
  let lastGroup: string | undefined;

  return (
    <div ref={root} className="relative">
      <div
        className={cn(
          "flex min-h-9 flex-wrap items-center gap-1.5 rounded-md border border-input bg-background px-2 py-1 transition-colors focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2 focus-within:ring-offset-background",
          props.invalid && "border-danger",
          disabled && "cursor-not-allowed opacity-50",
        )}
        onClick={() => !disabled && input.current?.focus()}
      >
        {props.multiple &&
          selected.map((value) => (
            <span
              key={value}
              className="inline-flex items-center gap-1 rounded-full border border-border bg-muted px-2 py-0.5 text-xs"
            >
              {byValue.get(value)?.label ?? value}
              <button
                type="button"
                aria-label={`Rimuovi ${byValue.get(value)?.label ?? value}`}
                className="rounded-full text-muted-foreground hover:text-foreground"
                onClick={(event) => {
                  event.stopPropagation();
                  props.onChange(props.value.filter((v) => v !== value));
                }}
              >
                <X className="size-3" aria-hidden />
              </button>
            </span>
          ))}
        <input
          ref={input}
          id={id}
          role="combobox"
          aria-expanded={open}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-describedby={props["aria-describedby"]}
          aria-invalid={props["aria-invalid"]}
          autoComplete="off"
          disabled={disabled}
          className="min-w-24 flex-1 bg-transparent px-1 py-1 text-sm outline-none placeholder:text-muted-foreground focus-visible:ring-0 focus-visible:ring-offset-0"
          placeholder={props.multiple && selected.length ? "Aggiungi…" : (placeholder ?? "Cerca…")}
          value={open ? query : (singleLabel ?? "")}
          onFocus={() => setOpen(true)}
          onChange={(event) => {
            if (!open) {
              // il campo mostra l'etichetta scelta: il primo carattere digitato avvia una nuova ricerca
              const native = event.nativeEvent as InputEvent;
              setQuery(native.data ?? "");
            } else {
              setQuery(event.target.value);
            }
            setOpen(true);
          }}
          onKeyDown={onKeyDown}
        />
        {!props.multiple && props.clearable && props.value && !disabled && (
          <button
            type="button"
            aria-label="Rimuovi selezione"
            className="rounded p-1 text-muted-foreground hover:text-foreground"
            onClick={(event) => {
              event.stopPropagation();
              props.onChange("");
            }}
          >
            <X className="size-3.5" aria-hidden />
          </button>
        )}
        <ChevronsUpDown className="size-4 shrink-0 text-muted-foreground" aria-hidden />
      </div>
      {open && (
        <ul
          id={listId}
          role="listbox"
          aria-multiselectable={props.multiple || undefined}
          className="absolute z-30 mt-1 max-h-64 w-full overflow-auto rounded-lg border border-border bg-card p-1 shadow-raised"
        >
          {filtered.length === 0 && (
            <li className="px-3 py-2 text-sm text-muted-foreground">{emptyLabel}</li>
          )}
          {filtered.map((option, index) => {
            const header = option.group !== lastGroup ? option.group : undefined;
            lastGroup = option.group;
            const isSelected = selected.includes(option.value);
            return (
              <li key={option.value} role="presentation">
                {header && (
                  <p className="px-3 pb-1 pt-2 text-2xs font-semibold uppercase tracking-widest text-muted-foreground">
                    {header}
                  </p>
                )}
                <div
                  role="option"
                  aria-selected={isSelected}
                  onMouseEnter={() => setActive(index)}
                  onMouseDown={(event) => {
                    event.preventDefault(); // non far perdere il focus all'input
                    choose(option);
                  }}
                  className={cn(
                    "flex cursor-pointer items-start gap-2 rounded-md px-3 py-1.5 text-sm",
                    index === active && "bg-muted",
                  )}
                >
                  <Check
                    className={cn("mt-0.5 size-4 shrink-0 text-accent", !isSelected && "invisible")}
                    aria-hidden
                  />
                  <span className="min-w-0">
                    <span className="block break-words">{option.label}</span>
                    {option.description && (
                      <span className="block text-xs text-muted-foreground">
                        {option.description}
                      </span>
                    )}
                  </span>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
