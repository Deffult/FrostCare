import { render } from "@testing-library/react";
import type { ReactNode } from "react";
import { I18nProvider } from "../i18n";
import { ToastProvider } from "../components/ui";

export function renderWithProviders(ui: ReactNode, lang: "en" | "ar" = "en") {
  localStorage.setItem("frostcare.lang", lang);
  return render(
    <I18nProvider>
      <ToastProvider>{ui}</ToastProvider>
    </I18nProvider>,
  );
}

export interface MockRoute {
  match: (url: string, method: string) => boolean;
  status?: number;
  body?: unknown;
}

export function mockFetch(routes: MockRoute[]) {
  const calls: { url: string; method: string; body?: unknown }[] = [];
  const fn = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input.toString();
    const method = (init?.method ?? "GET").toUpperCase();
    calls.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : undefined });
    const route = routes.find((candidate) => candidate.match(url, method));
    const status = route?.status ?? 200;
    const payload = route?.body ?? {};
    return new Response(status === 204 ? null : JSON.stringify(payload), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  };
  globalThis.fetch = fn as unknown as typeof fetch;
  return calls;
}
