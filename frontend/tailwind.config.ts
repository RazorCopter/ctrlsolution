import type { Config } from "tailwindcss";
import animate from "tailwindcss-animate";

/**
 * Linguaggio visivo enterprise e sobrio: base neutra zinc, un solo accento (indigo),
 * colori semantici dedicati agli stati contabili (ok / da verificare / anomalia).
 * I valori vivono come variabili CSS in src/styles/index.css, così il tema chiaro e
 * scuro condividono gli stessi token.
 */
export default {
  darkMode: ["class", '[data-theme="dark"]'],
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: "hsl(var(--background) / <alpha-value>)",
        foreground: "hsl(var(--foreground) / <alpha-value>)",
        card: "hsl(var(--card) / <alpha-value>)",
        "card-foreground": "hsl(var(--card-foreground) / <alpha-value>)",
        // Stratificazione: `elevated` sta sopra la card, `sunken` è un incavo dentro la card.
        elevated: "hsl(var(--elevated) / <alpha-value>)",
        sunken: "hsl(var(--sunken) / <alpha-value>)",
        muted: "hsl(var(--muted) / <alpha-value>)",
        "muted-foreground": "hsl(var(--muted-foreground) / <alpha-value>)",
        border: "hsl(var(--border) / <alpha-value>)",
        input: "hsl(var(--input) / <alpha-value>)",
        ring: "hsl(var(--ring) / <alpha-value>)",
        primary: {
          DEFAULT: "hsl(var(--accent) / <alpha-value>)",
          foreground: "hsl(var(--accent-foreground) / <alpha-value>)",
        },
        secondary: {
          DEFAULT: "hsl(var(--muted) / <alpha-value>)",
          foreground: "hsl(var(--foreground) / <alpha-value>)",
        },
        destructive: {
          DEFAULT: "hsl(var(--danger) / <alpha-value>)",
          foreground: "hsl(var(--card-foreground) / <alpha-value>)",
        },
        accent: {
          DEFAULT: "hsl(var(--accent) / <alpha-value>)",
          foreground: "hsl(var(--accent-foreground) / <alpha-value>)",
          subtle: "hsl(var(--accent-subtle) / <alpha-value>)",
        },
        ok: {
          DEFAULT: "hsl(var(--ok) / <alpha-value>)",
          subtle: "hsl(var(--ok-subtle) / <alpha-value>)",
        },
        warn: {
          DEFAULT: "hsl(var(--warn) / <alpha-value>)",
          subtle: "hsl(var(--warn-subtle) / <alpha-value>)",
        },
        danger: {
          DEFAULT: "hsl(var(--danger) / <alpha-value>)",
          subtle: "hsl(var(--danger-subtle) / <alpha-value>)",
          action: "hsl(var(--danger-action) / <alpha-value>)",
          foreground: "hsl(var(--danger-foreground) / <alpha-value>)",
        },
        // Velo dei dialog: derivato dall'ombra, così scurisce il tema chiaro e resta
        // credibile su quello scuro (un nero fisso al 50% sul navy non si vedeva).
        scrim: "hsl(var(--shadow) / <alpha-value>)",
        // Tooltip: superficie in controtendenza rispetto alla pagina (vedi index.css).
        tooltip: {
          DEFAULT: "hsl(var(--tooltip) / <alpha-value>)",
          foreground: "hsl(var(--tooltip-foreground) / <alpha-value>)",
          border: "hsl(var(--tooltip-border) / <alpha-value>)",
        },
        // Marchio: resta navy in entrambi i temi, usato solo dal pannello di accesso.
        brand: {
          DEFAULT: "hsl(var(--brand) / <alpha-value>)",
          foreground: "hsl(var(--brand-foreground) / <alpha-value>)",
          line: "hsl(var(--brand-line) / <alpha-value>)",
        },
        // Serie dei grafici: palette fredda, mai ambra/rosso/verde (riservati agli stati).
        chart: {
          1: "hsl(var(--chart-1) / <alpha-value>)",
          2: "hsl(var(--chart-2) / <alpha-value>)",
          3: "hsl(var(--chart-3) / <alpha-value>)",
          4: "hsl(var(--chart-4) / <alpha-value>)",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      fontSize: {
        "2xs": ["0.6875rem", { lineHeight: "1rem" }],
      },
      borderRadius: {
        lg: "var(--radius)",
        md: "calc(var(--radius) - 2px)",
        sm: "calc(var(--radius) - 4px)",
      },
      boxShadow: {
        subtle: "0 1px 2px 0 hsl(var(--shadow) / 0.06), 0 1px 3px 0 hsl(var(--shadow) / 0.08)",
        raised: "0 4px 12px -2px hsl(var(--shadow) / 0.12)",
      },
      // Microtransizioni brevi (150-220ms) su opacity/transform: vedi --motion-* in index.css.
      transitionDuration: {
        DEFAULT: "150ms",
        fast: "var(--motion-fast)",
        base: "var(--motion-base)",
        slow: "var(--motion-slow)",
      },
      transitionTimingFunction: {
        "ease-out-soft": "var(--ease-out)",
      },
      keyframes: {
        "fade-in": { from: { opacity: "0" }, to: { opacity: "1" } },
        "slide-up": {
          from: { opacity: "0", transform: "translateY(4px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        "slide-in-left": {
          from: { transform: "translateX(-100%)" },
          to: { transform: "translateX(0)" },
        },
      },
      animation: {
        "fade-in": "fade-in 150ms ease-out",
        "slide-up": "slide-up 200ms ease-out",
        "slide-in-left": "slide-in-left 220ms var(--ease-out)",
      },
    },
  },
  plugins: [animate],
} satisfies Config;
