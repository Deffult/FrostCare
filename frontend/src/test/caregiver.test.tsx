import { describe, expect, it } from "vitest";
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CaregiverPortal } from "../pages/CaregiverPortal";
import { mockFetch, renderWithProviders } from "./utils";

const relationship = {
  id: "rel-1",
  patient_user_id: "pat-1",
  patient_name: "Amina",
  relationship_label: "Daughter",
  consents: [
    { scope: "appointments", granted: true },
    { scope: "tasks", granted: true },
    { scope: "symptoms", granted: false },
    { scope: "care_instructions", granted: false },
    { scope: "notes", granted: false },
  ],
};

const task = { id: "task-1", title: "Collect prescription", status: "pending", due_on: null };

describe("caregiver portal", () => {
  it("shows only granted scopes and marks the rest as not shared", async () => {
    mockFetch([
      { match: (url) => url.endsWith("/caregivers/patients"), body: [relationship] },
      { match: (url) => url.endsWith("/patients/pat-1/appointments"), body: [] },
      { match: (url) => url.endsWith("/patients/pat-1/symptoms"), status: 403, body: { detail: "forbidden" } },
      { match: (url) => url.endsWith("/patients/pat-1/instructions"), status: 403, body: { detail: "forbidden" } },
      { match: (url) => url.endsWith("/patients/pat-1/tasks"), body: [task] },
      { match: (url) => url.endsWith("/patients/pat-1/caregiver-notes"), status: 403, body: { detail: "forbidden" } },
    ]);
    renderWithProviders(<CaregiverPortal />);

    expect(await screen.findByText("Collect prescription")).toBeInTheDocument();
    expect(screen.getAllByText("Not shared with you")).toHaveLength(3);
    expect(screen.getByText("Daughter")).toBeInTheDocument();
  });

  it("marks a shared task done through the API", async () => {
    const calls = mockFetch([
      { match: (url) => url.endsWith("/caregivers/patients"), body: [relationship] },
      { match: (url) => url.endsWith("/patients/pat-1/appointments"), body: [] },
      { match: (url) => url.endsWith("/patients/pat-1/symptoms"), status: 403, body: {} },
      { match: (url) => url.endsWith("/patients/pat-1/instructions"), status: 403, body: {} },
      { match: (url, method) => url.endsWith("/patients/pat-1/tasks") && method === "GET", body: [task] },
      { match: (url, method) => url.endsWith("/patients/pat-1/tasks/task-1") && method === "PATCH", body: { ...task, status: "done" } },
      { match: (url) => url.endsWith("/patients/pat-1/caregiver-notes"), status: 403, body: {} },
    ]);
    renderWithProviders(<CaregiverPortal />);

    const row = (await screen.findByText("Collect prescription")).closest("li") as HTMLElement;
    await userEvent.click(within(row).getByRole("button", { name: /mark done/i }));

    await waitFor(() => {
      const patch = calls.find((call) => call.method === "PATCH");
      expect(patch?.url).toContain("/api/patients/pat-1/tasks/task-1");
      expect(patch?.body).toMatchObject({ status: "done" });
    });
  });
});
