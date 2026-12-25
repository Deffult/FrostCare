/** Typed API client. Cookies carry the session; a CSRF header is added to writes. */

export type Role = "patient" | "caregiver" | "clinician";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  preferred_language: "en" | "ar";
  created_at: string;
}

export interface Symptom {
  id: string;
  patient_user_id: string;
  name: string;
  name_ar: string | null;
  severity: number;
  onset_at: string;
  pattern: "continuous" | "intermittent";
  notes: string | null;
  source: string;
  clinician_reviewed_at: string | null;
  clinician_review_note: string | null;
  created_at: string;
  updated_at: string;
}

export interface Appointment {
  id: string;
  patient_user_id: string;
  title: string;
  title_ar: string | null;
  appointment_type: string;
  location: string | null;
  location_ar: string | null;
  starts_at: string;
  ends_at: string | null;
  status: "scheduled" | "completed" | "cancelled";
  notes: string | null;
  preparation_checklist: { key: string; label: string; done: boolean }[];
  reminder_minutes_before: number;
  cancelled_at: string | null;
  cancellation_reason: string | null;
  created_at: string;
}

export interface Task {
  id: string;
  patient_user_id: string;
  created_by_user_id: string;
  assigned_to_user_id: string | null;
  title: string;
  title_ar: string | null;
  description: string | null;
  due_at: string | null;
  status: "pending" | "done" | "cancelled";
  completed_at: string | null;
  created_at: string;
}

export interface Instruction {
  id: string;
  patient_user_id: string;
  author_user_id: string;
  title: string;
  title_ar: string | null;
  body_text: string;
  body_text_ar: string | null;
  language: "en" | "ar";
  created_at: string;
  updated_at: string;
}

export interface Explanation {
  id: string;
  instruction_id: string;
  patient_user_id: string;
  provider: string;
  model: string | null;
  mode: "live" | "demo";
  language: "en" | "ar";
  status: "ok" | "needs_review" | "error";
  output: {
    summary: string;
    plain_language_terms: { term: string; explanation: string }[];
    checklist: { text: string; source_sentence: string }[];
    unclear_statements: { text: string; reason: string }[];
    questions_for_care_team: string[];
    contact_care_team: boolean;
    source_text: string;
    disclaimer: string;
    ai_generated: boolean;
    mock_notice?: string;
  };
  safety_flags: { code: string; severity: string; message: string; evidence?: string }[];
  latency_ms: number | null;
  created_at: string;
}

export interface Notification {
  id: string;
  category: string;
  title: string;
  body: string | null;
  link: string | null;
  read_at: string | null;
  created_at: string;
}

export interface Readiness {
  patient_user_id: string;
  items: { key: string; label_en: string; label_ar: string; done: boolean; done_at: string | null }[];
  completed: number;
  total: number;
  updated_at: string | null;
}

export interface Weather {
  status: "ok" | "unavailable";
  location_label: string;
  location_label_ar: string | null;
  provider: string;
  fetched_at: string | null;
  current: {
    temperature_c: number | null;
    apparent_c: number | null;
    humidity_pct: number | null;
    precipitation_mm: number | null;
    wind_kph: number | null;
    condition_en: string;
    condition_ar: string;
  } | null;
  forecast: {
    date: string;
    min_c: number | null;
    max_c: number | null;
    precipitation_probability: number | null;
    condition_en: string;
    condition_ar: string;
  }[];
  error: string | null;
  notice: string | null;
}

export interface Relationship {
  id: string;
  caregiver_user_id: string;
  caregiver_name: string;
  caregiver_email: string;
  patient_user_id: string;
  patient_name: string;
  status: "pending" | "active" | "revoked";
  relationship_label: string | null;
  invited_at: string;
  accepted_at: string | null;
  consents: { scope: string; granted: boolean }[];
}

export interface PatientSummary {
  patient_user_id: string;
  full_name: string;
  email: string;
  treatment_context: string | null;
  city: string | null;
  upcoming_appointments: number;
  symptoms_last_7_days: number;
  last_symptom_at: string | null;
}

export interface Dashboard {
  greeting_name: string;
  greeting_name_ar: string | null;
  upcoming_appointments: Appointment[];
  recent_symptoms: Symptom[];
  readiness: Readiness;
  pending_tasks: Task[];
  instructions: Instruction[];
  notifications: Notification[];
  unread_notifications: number;
  weather: Weather | null;
}

export interface Profile {
  id: string;
  user_id: string;
  date_of_birth: string | null;
  treatment_context: string | null;
  treatment_phase: string | null;
  city: string | null;
  timezone: string;
  latitude: number | null;
  longitude: number | null;
  emergency_contact_name: string | null;
  emergency_contact_phone: string | null;
}

export interface ClinicianPatientDetail {
  patient: Profile | null;
  user: User;
  appointments: Appointment[];
  symptoms: Symptom[];
  instructions: Instruction[];
  follow_ups: { id: string; summary: string; due_at: string | null; status: string; created_at: string }[];
  escalations: { id: string; label: string; reason: string; action_taken: string | null; created_at: string }[];
}

export interface AiStatus {
  mode: "live" | "demo";
  provider: string;
  model: string;
  notice: string;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
    this.name = "ApiError";
  }
}

function cookie(name: string): string {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : "";
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (!["GET", "HEAD"].includes(method)) headers["X-CSRF-Token"] = cookie("frostcare_csrf");

  const response = await fetch(`/api${path}`, {
    method,
    headers,
    credentials: "include",
    body: body === undefined ? undefined : JSON.stringify(body),
  });

  if (response.status === 204) return undefined as T;
  const text = await response.text();
  const payload = text ? JSON.parse(text) : null;
  if (!response.ok) {
    let message = "Something went wrong.";
    if (payload && typeof payload.detail === "string") message = payload.detail;
    else if (payload && Array.isArray(payload.errors) && payload.errors[0]?.msg) message = payload.errors[0].msg;
    throw new ApiError(response.status, message);
  }
  return payload as T;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body),
  patch: <T>(path: string, body?: unknown) => request<T>("PATCH", path, body),
  put: <T>(path: string, body?: unknown) => request<T>("PUT", path, body),
  del: <T>(path: string) => request<T>("DELETE", path),
};
