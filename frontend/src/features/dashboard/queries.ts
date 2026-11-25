import { keepPreviousData, useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";

import { filtersToSearch, type DashboardFilters } from "./filters";
import type { Dashboard, KpiSettings } from "./types";

export function useDashboard(filters: DashboardFilters) {
  const query = filtersToSearch(filters).toString();
  return useQuery({
    queryKey: ["kpi-dashboard", query],
    queryFn: () => api.get<Dashboard>(`/kpi/dashboard${query ? `?${query}` : ""}`),
    placeholderData: keepPreviousData,
  });
}

export function useKpiSettings() {
  return useQuery({
    queryKey: ["kpi-settings"],
    queryFn: () => api.get<KpiSettings>("/kpi/settings"),
  });
}
