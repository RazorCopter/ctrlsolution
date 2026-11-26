import { defineConfig } from "@playwright/test";

/**
 * E2E contro un backend Django reale su un database dedicato (`archgate_e2e`, mai quello di
 * sviluppo): `manage.py e2e_reset` lo crea/azzera e riesegue i dati di base prima di avviare il
 * server. Frontend Vite su 8181 che inoltra /api al backend di test su 8100.
 *
 * Browser: su Windows si usa Microsoft Edge già installato (`channel: msedge`); altrove il
 * Chromium di Playwright (`npx playwright install chromium`). `E2E_BROWSER_CHANNEL` lo
 * sovrascrive (stringa vuota = Chromium incluso in Playwright).
 */
const isWindows = process.platform === "win32";
const python = isWindows ? "..\\.venv\\Scripts\\python" : "../.venv/bin/python";
const channel = process.env.E2E_BROWSER_CHANNEL ?? (isWindows ? "msedge" : "");

const API_PORT = 8100;
const WEB_PORT = 8181;

const dbEnv = {
  DJANGO_DEBUG: "True",
  LOGIN_THROTTLE_RATE: "1000/min", // i test fanno molti login ravvicinati (il limite reale resta 10/min)
  POSTGRES_DB: "archgate_e2e",
  POSTGRES_HOST: process.env.POSTGRES_HOST ?? "127.0.0.1",
  POSTGRES_PORT: process.env.POSTGRES_PORT ?? "5434",
  // M5 B2.2 Blocco B: scratch per il backup applicativo creato dall'E2E (database-backup.spec.ts).
  // Mai lo stesso percorso dello sviluppo locale o di un deploy reale.
  BACKUP_DIR: process.env.BACKUP_DIR ?? "../.e2e-backups",
};

export default defineConfig({
  testDir: "./e2e",
  timeout: 120_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"], ["html", { open: "never", outputFolder: "playwright-report" }]],
  outputDir: "test-results",
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    locale: "it-IT",
    timezoneId: "Europe/Rome",
    viewport: { width: 1440, height: 900 },
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
    ...(channel ? { channel } : {}),
  },
  webServer: [
    {
      command: `${python} manage.py e2e_reset && ${python} manage.py runserver ${API_PORT} --noreload`,
      cwd: "../backend",
      url: `http://127.0.0.1:${API_PORT}/health`,
      env: dbEnv,
      timeout: 180_000,
      reuseExistingServer: false,
    },
    {
      command: `npm run dev -- --port ${WEB_PORT} --strictPort`,
      url: `http://localhost:${WEB_PORT}`,
      env: { VITE_PROXY_TARGET: `http://127.0.0.1:${API_PORT}` },
      timeout: 120_000,
      reuseExistingServer: false,
    },
  ],
});
