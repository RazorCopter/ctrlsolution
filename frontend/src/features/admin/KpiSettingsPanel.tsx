import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, Save, TriangleAlert } from "lucide-react";
import { useEffect, useState } from "react";

import { Button, Input } from "@/components/Controls";
import { Field } from "@/components/Field";
import { ErrorState, LoadingState } from "@/components/UiState";
import { useKpiSettings } from "@/features/dashboard/queries";
import { pct } from "@/features/dashboard/fmt";
import type { Dashboard, KpiSettings } from "@/features/dashboard/types";
import { errorMessage } from "@/features/projects/queries";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/dates";

type Values = Pick<
  KpiSettings,
  "weight_blocking" | "weight_non_blocking" | "readiness_days" | "coverage_days"
>;

const FIELDS: {
  key: keyof Values;
  label: string;
  help: string;
  min: number;
  max: number;
  unit: string;
}[] = [
  {
    key: "weight_blocking",
    label: "Peso BLOCCANTE",
    help: "Peso dei controlli bloccanti nell'IAA ponderato.",
    min: 1,
    max: 10,
    unit: "",
  },
  {
    key: "weight_non_blocking",
    label: "Peso NON BLOCCANTE",
    help: "Peso dei controlli non bloccanti nell'IAA ponderato.",
    min: 1,
    max: 10,
    unit: "",
  },
  {
    key: "readiness_days",
    label: "Soglia readiness go-live",
    help: "Un progetto con bloccanti aperti è Rosso se il go-live cade entro questi giorni (o è passato).",
    min: 1,
    max: 365,
    unit: "giorni",
  },
  {
    key: "coverage_days",
    label: "Finestra di copertura",
    help: "Un progetto attivo è coperto se ha una sessione eseguita negli ultimi N giorni.",
    min: 1,
    max: 365,
    unit: "giorni",
  },
];

interface Effect {
  weighted: [string | null, string | null];
  red: [number, number];
  orange: [number, number];
  coverage: [string | null, string | null];
}

const snapshot = (d: Dashboard) => ({
  weighted: d.cards.iaa_weighted_banca,
  red: d.cards.at_risk.red,
  orange: d.cards.at_risk.orange,
  coverage: d.cards.coverage.pct,
});

/** Parametri KPI (solo Admin): pesi dell'IAA ponderato, soglia go-live e finestra di copertura. */
export function KpiSettingsPanel() {
  const queryClient = useQueryClient();
  const settings = useKpiSettings();
  const [values, setValues] = useState<Values | null>(null);
  const [effect, setEffect] = useState<Effect | null>(null);

  useEffect(() => {
    if (settings.data) {
      const { weight_blocking, weight_non_blocking, readiness_days, coverage_days } = settings.data;
      setValues({ weight_blocking, weight_non_blocking, readiness_days, coverage_days });
    }
  }, [settings.data]);

  const save = useMutation({
    mutationFn: async (v: Values) => {
      const before = snapshot(await api.get<Dashboard>("/kpi/dashboard"));
      const saved = await api.patch<KpiSettings>("/kpi/settings", {
        ...v,
        expected_version: settings.data?.version,
      });
      const after = snapshot(await api.get<Dashboard>("/kpi/dashboard"));
      return {
        saved,
        effect: {
          weighted: [before.weighted, after.weighted],
          red: [before.red, after.red],
          orange: [before.orange, after.orange],
          coverage: [before.coverage, after.coverage],
        } as Effect,
      };
    },
    onSuccess: async ({ saved, effect: result }) => {
      setEffect(result);
      queryClient.setQueryData(["kpi-settings"], saved);
      await queryClient.invalidateQueries({ queryKey: ["kpi-dashboard"] });
    },
  });

  if (settings.isLoading || !values) return <LoadingState rows={2} />;
  if (settings.isError || !settings.data)
    return <ErrorState title="Impossibile caricare i parametri KPI" />;
  const s = settings.data;
  const invalid = FIELDS.some(
    (f) => !Number.isInteger(values[f.key]) || values[f.key] < f.min || values[f.key] > f.max,
  );
  const dirty = FIELDS.some((f) => values[f.key] !== s[f.key]);

  return (
    <div
      className="space-y-4 rounded-xl border border-border bg-card p-6"
      data-testid="kpi-settings"
    >
      <p className="flex items-start gap-2 rounded-lg border border-warn/40 bg-warn-subtle px-3 py-2 text-sm text-warn">
        <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
        <span>
          Un cambio ricalcola retroattivamente tutti i KPI, anche per i periodi passati: finché non
          ci saranno gli snapshot dei report (M4) non si conserva il valore precedente.
        </span>
      </p>
      <form
        className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
        noValidate
        onSubmit={(e) => {
          e.preventDefault();
          if (!invalid && dirty) save.mutate(values);
        }}
      >
        {FIELDS.map((f) => (
          <Field
            key={f.key}
            label={f.label}
            help={f.help}
            description={f.unit ? `${f.min}–${f.max} ${f.unit}` : `${f.min}–${f.max}`}
            error={
              Number.isInteger(values[f.key]) && values[f.key] >= f.min && values[f.key] <= f.max
                ? undefined
                : `Valore tra ${f.min} e ${f.max}.`
            }
          >
            <Input
              type="number"
              className="w-full"
              min={f.min}
              max={f.max}
              value={Number.isNaN(values[f.key]) ? "" : values[f.key]}
              onChange={(e) =>
                setValues({
                  ...values,
                  [f.key]: e.target.value === "" ? Number.NaN : Number(e.target.value),
                })
              }
            />
          </Field>
        ))}
        <div className="flex flex-wrap items-center gap-3 sm:col-span-2 xl:col-span-4">
          <Button type="submit" variant="primary" disabled={invalid || !dirty || save.isPending}>
            {save.isPending ? (
              <Loader2 className="size-4 animate-spin" aria-hidden />
            ) : (
              <Save className="size-4" aria-hidden />
            )}
            Salva parametri
          </Button>
          <span className="text-xs text-muted-foreground">
            Versione {s.version} · ultimo aggiornamento {formatDate(s.updated_at.slice(0, 10))}
            {s.updated_by ? ` da ${s.updated_by}` : ""}
          </span>
        </div>
      </form>
      {save.isError && (
        <p
          role="alert"
          className="rounded-lg border border-danger/30 bg-danger-subtle p-3 text-sm text-danger"
        >
          {errorMessage(save.error)}
        </p>
      )}
      {effect && (
        <div
          role="status"
          data-testid="kpi-settings-effect"
          className="rounded-lg border border-ok/30 bg-ok-subtle p-3 text-sm text-ok"
        >
          <strong>Parametri salvati.</strong> Effetto sul cruscotto: IAA ponderato{" "}
          {pct(effect.weighted[0])} → {pct(effect.weighted[1])} · a rischio (rosso) {effect.red[0]}{" "}
          → {effect.red[1]} · arancioni {effect.orange[0]} → {effect.orange[1]} · copertura{" "}
          {pct(effect.coverage[0], 1)} → {pct(effect.coverage[1], 1)}.
        </div>
      )}
    </div>
  );
}
