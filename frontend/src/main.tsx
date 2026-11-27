import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import * as Tooltip from "@radix-ui/react-tooltip";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import App from "@/App";
import { ToastProvider } from "@/components/Toast";
import { SessionProvider } from "@/features/auth/session";
import { applyTheme, readStoredTheme } from "@/lib/utils";
import "@/i18n";
import "@/styles/index.css";

// Il tema va applicato all'avvio, non dentro la shell: la pagina di accesso sta fuori dalla
// shell e prima restava sempre chiara, qualunque preferenza avesse salvato l'utente.
applyTheme(readStoredTheme());

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
      // Le sessioni scadute sono gestite dal modale di re-login, non con un retry.
      retry: (failureCount, error) =>
        failureCount < 2 && !(error instanceof Error && error.name === "ApiError"),
    },
  },
});

const container = document.getElementById("root");
if (container === null) {
  throw new Error("Elemento #root non trovato.");
}

createRoot(container).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <SessionProvider>
          <ToastProvider>
            <Tooltip.Provider delayDuration={250} skipDelayDuration={100}>
              <App />
            </Tooltip.Provider>
          </ToastProvider>
        </SessionProvider>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
