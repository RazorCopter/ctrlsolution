import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

import type { ReportDetail, ReportListFilters, ReportPage } from "./types";

export function reportListQuery(filters: ReportListFilters, userId: number | undefined): string {
  const params = new URLSearchParams();
  if (filters.kind) params.set("kind", filters.kind);
  if (filters.status) params.set("status", filters.status);
  if (filters.generatedFrom) params.set("generated_from", filters.generatedFrom);
  if (filters.generatedTo) params.set("generated_to", filters.generatedTo);
  if (filters.mine && userId !== undefined) params.set("generated_by", String(userId));
  return params.toString();
}

function cursorOf(next: string | null): string | undefined {
  if (!next) return undefined;
  return new URL(next, window.location.origin).searchParams.get("cursor") ?? undefined;
}

/** Elenco paginato a cursore (più recente per primo): "Carica altri" segue il cursore dell'API. */
export function useReports(filters: ReportListFilters, userId: number | undefined) {
  const query = reportListQuery(filters, userId);
  return useInfiniteQuery({
    queryKey: ["reports", query],
    initialPageParam: "",
    queryFn: ({ pageParam }) => {
      const params = new URLSearchParams(query);
      if (pageParam) params.set("cursor", pageParam);
      return api.get<ReportPage>(`/reports?${params.toString()}`);
    },
    getNextPageParam: (last) => cursorOf(last.next),
  });
}

export function useReportDetail(id: string | undefined, enabled = true) {
  return useQuery({
    queryKey: ["report", id],
    enabled: enabled && Boolean(id),
    queryFn: () => api.get<ReportDetail>(`/reports/${id}`),
  });
}

/** Crea snapshot + PDF (sincrono). Il corpo arriva già pronto: vedi `buildPortfolioRequest`. */
export function useGenerateReport() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: Record<string, unknown>) => api.post<ReportDetail>("/reports", body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["reports"] }),
  });
}

/** Nuovo `ReportFile` dallo snapshot ESISTENTE: nessun ricalcolo dei dati. */
export function useRenderAgain() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api.post<ReportDetail>(`/reports/${id}/render`),
    onSuccess: (_data, id) => {
      void queryClient.invalidateQueries({ queryKey: ["reports"] });
      void queryClient.invalidateQueries({ queryKey: ["report", id] });
    },
  });
}
