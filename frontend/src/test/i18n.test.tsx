import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { I18nProvider, useI18n } from "../i18n";

function Probe() {
  const { n, pct, lang, dir, t } = useI18n();
  return (
    <div>
      <span data-testid="lang">{lang}</span>
      <span data-testid="dir">{dir}</span>
      <span data-testid="num">{n(38)}</span>
      <span data-testid="pct">{pct(0.38)}</span>
      <span data-testid="key">{t("readiness.progress", { done: n(3), total: n(8) })}</span>
    </div>
  );
}

describe("language and numeral formatting", () => {
  it("formats numbers and percent in Arabic-Indic digits for Arabic", () => {
    localStorage.setItem("frostcare.lang", "ar");
    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    );
    expect(screen.getByTestId("lang")).toHaveTextContent("ar");
    expect(screen.getByTestId("dir")).toHaveTextContent("rtl");
    expect(screen.getByTestId("num")).toHaveTextContent("٣٨");
    expect(screen.getByTestId("pct")).toHaveTextContent("٣٨٪");
    expect(screen.getByTestId("key")).toHaveTextContent("٣ من ٨");
  });

  it("keeps Latin digits and percent in English", () => {
    localStorage.setItem("frostcare.lang", "en");
    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    );
    expect(screen.getByTestId("num")).toHaveTextContent("38");
    expect(screen.getByTestId("pct")).toHaveTextContent("38%");
    expect(screen.getByTestId("dir")).toHaveTextContent("ltr");
  });

  it("sets the document direction and language", () => {
    localStorage.setItem("frostcare.lang", "ar");
    render(
      <I18nProvider>
        <Probe />
      </I18nProvider>,
    );
    expect(document.documentElement.dir).toBe("rtl");
    expect(document.documentElement.lang).toBe("ar");
  });
});
