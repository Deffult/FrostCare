import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { en } from "./en";
import { ar } from "./ar";

export type Lang = "en" | "ar";
type Vars = Record<string, string | number>;

interface I18nValue {
  lang: Lang;
  dir: "ltr" | "rtl";
  setLang: (lang: Lang) => void;
  t: (key: string, vars?: Vars) => string;
  n: (value: number) => string;
  pct: (ratio: number) => string;
}

const dictionaries: Record<Lang, unknown> = { en, ar };
const I18nContext = createContext<I18nValue | null>(null);

function lookup(dictionary: unknown, path: string): string | undefined {
  let node: unknown = dictionary;
  for (const part of path.split(".")) {
    if (typeof node !== "object" || node === null) return undefined;
    node = (node as Record<string, unknown>)[part];
  }
  return typeof node === "string" ? node : undefined;
}

export function I18nProvider({ children, initial }: { children: ReactNode; initial?: Lang }) {
  const [lang, setLangState] = useState<Lang>(() => {
    const stored = typeof localStorage !== "undefined" ? localStorage.getItem("frostcare.lang") : null;
    if (stored === "en" || stored === "ar") return stored;
    return initial ?? "en";
  });

  const dir: "ltr" | "rtl" = lang === "ar" ? "rtl" : "ltr";

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = dir;
    try {
      localStorage.setItem("frostcare.lang", lang);
    } catch {
      /* storage may be unavailable in private mode */
    }
  }, [lang, dir]);

  const setLang = useCallback((next: Lang) => setLangState(next), []);

  const t = useCallback(
    (key: string, vars?: Vars) => {
      const template = lookup(dictionaries[lang], key) ?? lookup(en, key) ?? key;
      if (!vars) return template;
      return template.replace(/\{(\w+)\}/g, (_, name: string) => String(vars[name] ?? `{${name}}`));
    },
    [lang],
  );

  const n = useCallback(
    (value: number) => {
      const formatted = new Intl.NumberFormat("en-GB", { useGrouping: false, maximumFractionDigits: 0 }).format(value);
      return lang === "ar" ? formatted.replace(/[0-9]/g, (digit) => "٠١٢٣٤٥٦٧٨٩"[Number(digit)]) : formatted;
    },
    [lang],
  );

  const pct = useCallback(
    (ratio: number) => `${n(Math.round(ratio * 100))}${lang === "ar" ? "٪" : "%"}`,
    [lang, n],
  );

  const value = useMemo(() => ({ lang, dir, setLang, t, n, pct }), [lang, dir, setLang, t, n, pct]);
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nValue {
  const context = useContext(I18nContext);
  if (!context) throw new Error("useI18n must be used inside I18nProvider");
  return context;
}
