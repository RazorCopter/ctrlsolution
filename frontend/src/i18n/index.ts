import i18next from "i18next";
import { initReactI18next } from "react-i18next";

import it from "./it.json";

/** L'interfaccia è solo in italiano (Discovery §1.1). */
export const defaultNS = "translation";

void i18next.use(initReactI18next).init({
  resources: { it: { translation: it } },
  lng: "it",
  fallbackLng: "it",
  defaultNS,
  interpolation: { escapeValue: false },
  returnNull: false,
});

export default i18next;
