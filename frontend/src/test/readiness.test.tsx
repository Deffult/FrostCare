import { describe, expect, it } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ReadinessPage } from "../pages/Readiness";
import { mockFetch, renderWithProviders } from "./utils";

const plan = (done: number) => ({
  items: [
    { key: "water", label_en: "Drink water", label_ar: "اشرب ماء", done: false },
    { key: "labs", label_en: "Blood test results", label_ar: "نتائج التحاليل", done: false },
  ],
  completed: done,
  total: 2,
});

describe("winter readiness checklist", () => {
  it("saves the tick immediately, without a save button", async () => {
    const calls = mockFetch([
      { match: (url, method) => url.endsWith("/patients/me/readiness") && method === "GET", body: plan(0) },
      { match: (url, method) => url.endsWith("/patients/me/readiness") && method === "PUT", body: plan(1) },
    ]);
    renderWithProviders(<ReadinessPage />);

    const box = await screen.findByRole("checkbox", { name: /Drink water/ });
    await userEvent.click(box);

    await waitFor(() => {
      const put = calls.find((call) => call.method === "PUT");
      expect(put).toBeTruthy();
      const items = (put?.body as { items: { key: string; done: boolean }[] }).items;
      expect(items[0]).toMatchObject({ key: "water", done: true });
    });
    expect(await screen.findByText("Checklist saved")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /save checklist/i })).toBeNull();
  });

  it("shows a toast when the save fails instead of silently dropping the change", async () => {
    mockFetch([
      { match: (url, method) => url.endsWith("/patients/me/readiness") && method === "GET", body: plan(0) },
      { match: (url, method) => url.endsWith("/patients/me/readiness") && method === "PUT", status: 500, body: { detail: "boom" } },
    ]);
    renderWithProviders(<ReadinessPage />);

    await userEvent.click(await screen.findByRole("checkbox", { name: /Drink water/ }));
    expect(await screen.findByText(/Something went wrong/)).toBeInTheDocument();
  });
});
