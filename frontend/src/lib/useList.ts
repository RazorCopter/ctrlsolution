import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";

export interface Page<T> {
  results: T[];
  next: string | null;
}

/** Elenco semplice: segue la paginazione a cursore fino in fondo (liste di M1 < 500 righe). */
export function useList<T>(key: string, path: string, enabled = true) {
  return useQuery({
    queryKey: [key, path],
    enabled,
    queryFn: async () => {
      const first = await api.get<Page<T> | T[]>(path);
      if (Array.isArray(first)) return first;
      const all = [...first.results];
      let next = first.next;
      while (next) {
        const url = new URL(next, window.location.origin);
        const page = await api.get<Page<T>>(url.pathname.replace(/^\/api\/v1/, "") + url.search);
        all.push(...page.results);
        next = page.next;
      }
      return all;
    },
  });
}
