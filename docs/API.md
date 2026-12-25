# API

The backend serves a JSON API under `/api`. Interactive documentation generated from the code is at `/api/docs` while the server runs, and the raw schema is at `/api/openapi.json`. This document covers the conventions the schema cannot show: authentication, authorization per endpoint, and error shapes.

## Conventions

- **Content type**: `application/json` in both directions.
- **Authentication**: a session cookie, `frostcare_session`, set at login. There is no bearer token.
- **CSRF**: every non-GET request must send `X-CSRF-Token` with the value of the readable `frostcare_csrf` cookie. A missing or wrong token returns 403.
- **Identifiers**: ULID strings.
- **Time**: ISO 8601 with an offset, UTC in storage.
- **Patient ids**: routes use `{patient_id}`; the literal `me` is accepted for a patient's own record.

### Error shape

```json
{ "detail": "You do not have access to this record." }
```

| Status | Meaning |
| --- | --- |
| 400 | Malformed request the schema did not catch |
| 401 | No session, expired session, or revoked session |
| 403 | Authenticated but not allowed: wrong role, no consent, no assignment, or a bad CSRF token |
| 404 | No such record, or a record the caller may not learn about |
| 409 | A uniqueness conflict |
| 422 | Field validation failed; `errors` lists the fields |
| 502 | The configured AI provider failed. The failure is recorded, never replaced with demo output |

## Auth (`/api/auth`)

| Method | Path | Who | Notes |
| --- | --- | --- | --- |
| POST | `/register` | anyone | Creates a patient account, starts a session, audits `auth.register`. Password rules apply. |
| POST | `/login` | anyone | Rate limited per email and per IP. Failures audited with `outcome=deny`. |
| POST | `/logout` | any session | Revokes the session row and clears both cookies. |
| GET | `/me` | any session | Current user. |
| PATCH | `/me` | any session | Name and preferred language. City and coordinates are on the patient profile. |
| POST | `/password` | any session | Requires the current password; revokes every other session. |

## Patient (`/api/patients`)

| Method | Path | Who | Notes |
| --- | --- | --- | --- |
| GET | `/{patient_id}/profile` | self, caregiver `appointments`, clinician assigned | |
| PATCH | `/{patient_id}/profile` | self | |
| GET | `/{patient_id}/readiness` | self, caregiver `appointments` | Checklist items with bilingual labels and completion counts. |
| PUT | `/{patient_id}/readiness` | self | Replaces the item list; the server returns the recomputed percentage. |
| GET | `/{patient_id}/weather` | self, caregiver `appointments` | Cached snapshot for the saved coordinates, or an explicit unavailable state. |
| POST | `/{patient_id}/weather/refresh` | self | Fetches a new snapshot from Open-Meteo. |
| GET | `/{patient_id}/dashboard` | self, caregiver `appointments` | The patient home screen in one call: next appointment, recent symptoms, open tasks, unread notifications, weather. |
| GET | `/{patient_id}/audit` | self only | The caller's own audit events. |

## Symptoms (`/api/patients`)

| Method | Path | Who | Notes |
| --- | --- | --- | --- |
| GET | `/{patient_id}/symptoms` | self, caregiver `symptoms`, clinician assigned | Newest first; `name_ar` carries the Arabic name. |
| POST | `/{patient_id}/symptoms` | self | Severity 1-10, optional note, temperature and tags. |
| PATCH | `/{patient_id}/symptoms/{symptom_id}` | self | |
| DELETE | `/{patient_id}/symptoms/{symptom_id}` | self | |

## Appointments (`/api/patients`)

| Method | Path | Who | Notes |
| --- | --- | --- | --- |
| GET | `/{patient_id}/appointments` | self, caregiver `appointments`, clinician assigned | Includes the preparation checklist. |
| POST | `/{patient_id}/appointments` | self, clinician assigned | Title in both languages where the clinician supplies both. |
| PATCH | `/{patient_id}/appointments/{appointment_id}` | self, clinician assigned | Audited `appointment.update`. |
| POST | `/{patient_id}/appointments/{appointment_id}/cancel` | self, clinician assigned | Audited `appointment.cancel`. |

## Tasks (`/api/patients`)

| Method | Path | Who | Notes |
| --- | --- | --- | --- |
| GET | `/{patient_id}/tasks` | self, caregiver `tasks`, clinician assigned | |
| POST | `/{patient_id}/tasks` | self, caregiver `tasks`, clinician assigned | |
| PATCH | `/{patient_id}/tasks/{task_id}` | self, caregiver `tasks`, clinician assigned | Status is `pending` or `done`. This is how a caregiver ticks a shared task off. |

## Care instructions and the AI explainer (`/api`)

| Method | Path | Who | Notes |
| --- | --- | --- | --- |
| GET | `/ai/status` | any session | Mode (`demo` or `live`), provider and model name. Never the key. |
| GET | `/patients/{patient_id}/instructions` | self, caregiver `care_instructions`, clinician assigned | Bilingual: `title`, `title_ar`, `body_text`, `body_text_ar`. |
| POST | `/patients/{patient_id}/instructions` | clinician assigned | Audited `instruction.create`. |
| GET | `/instructions/{instruction_id}` | self, caregiver `care_instructions`, clinician assigned | |
| POST | `/instructions/{instruction_id}/explain` | self, caregiver `care_instructions`, clinician assigned | Runs the explainer in the requested language, validates it, stores it, audits `ai.explain`. Returns `status: "ok"` or `"needs_review"` with `safety_flags`. A provider failure returns 502 and is stored with `status: "error"`. |
| GET | `/instructions/{instruction_id}/explanations` | same | The history, so a flagged explanation stays visible. |

## Caregivers (`/api`)

| Method | Path | Who | Notes |
| --- | --- | --- | --- |
| GET | `/patients/{patient_id}/caregivers` | self | The care circle with each relationship's consent state. |
| POST | `/patients/{patient_id}/caregivers/invite` | self | Creates a pending relationship and an invitation for an email. |
| PATCH | `/caregivers/{relationship_id}/consent` | self | Grants or revokes one scope. Revocation takes effect on the next request. |
| POST | `/caregivers/{relationship_id}/revoke` | self | Ends the relationship and every scope with it. |
| GET | `/caregivers/invitations` | caregiver | Pending invitations addressed to the caller. |
| POST | `/caregivers/invitations/{relationship_id}/accept` | caregiver | Activates the relationship. |
| GET | `/caregivers/patients` | caregiver | Active relationships with the granted scopes. The portal calls this first. |
| GET | `/patients/{patient_id}/caregiver-notes` | self, caregiver `notes`, clinician assigned | |
| POST | `/patients/{patient_id}/caregiver-notes` | caregiver `notes` | Audited `caregiver_note.create`. |

## Clinician (`/api/clinician`)

Every route requires the clinician role. Patient routes additionally require an active assignment, checked per request; a missing assignment returns 403 and writes a deny audit row.

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/patients` | Assigned patients only: name in both languages, upcoming appointment count, symptoms in the last seven days, last entry date, open-record state. |
| POST | `/assignments` | Assigns a patient. Audited `clinician.assign`. |
| DELETE | `/assignments/{patient_id}` | Ends the assignment. Audited `clinician.unassign`. |
| GET | `/patients/{patient_id}` | The whole record for review: profile, appointments, symptoms, tasks, instructions, follow-ups, escalations, recent audit. Audited `clinician.patient_view`. |
| POST | `/patients/{patient_id}/symptoms/{symptom_id}/review` | Records a review comment and reviewer. Audited `symptom.review`. |
| POST | `/patients/{patient_id}/follow-ups` | Creates a follow-up. Audited `follow_up.create`. |
| PATCH | `/follow-ups/{follow_up_id}` | Closes or reopens. Audited `follow_up.close`. |
| POST | `/patients/{patient_id}/escalations` | Records an escalation the clinician decided on. Nothing creates one automatically. Audited `escalation.create`. |
| GET | `/patients/{patient_id}/audit` | The audit trail for that patient. |

## Notifications (`/api/notifications`)

| Method | Path | Notes |
| --- | --- | --- |
| GET | `` | The caller's notifications, newest first. |
| GET | `/unread-count` | `{ "count": n }`. |
| POST | `/{notification_id}/read` | Marks one read. |
| POST | `/read-all` | Marks all read. |

## Offline sync (`/api/sync`)

| Method | Path | Notes |
| --- | --- | --- |
| POST | `/symptoms` | Accepts a batch of symptom entries, each with a client-generated id. Upserts on that id, so retries are idempotent. Returns the accepted ids and the server time. |
| GET | `/events` | Sync events for the caller since a cursor. |

## System

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/health` | `{status, app, version, environment, ai: {mode, provider, model}, weather_provider}`. No secrets. |
| GET | `/api/disclaimer` | The short disclaimer and the emergency notice, for clients that need to render them. |
| GET | `/api/docs` | Interactive OpenAPI documentation. |

## Example: sign in and read the patient dashboard

```bash
curl -s -c jar.txt -X POST http://127.0.0.1:8000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"patient@demo.frostcare.app","password":"FrostCare-Demo-2027"}'

curl -s -b jar.txt http://127.0.0.1:8000/api/patients/me/dashboard | jq

CSRF=$(awk '$6 == "frostcare_csrf" {print $7}' jar.txt)
curl -s -b jar.txt -X PATCH http://127.0.0.1:8000/api/patients/me/tasks/TASK_ID \
  -H "Content-Type: application/json" -H "X-CSRF-Token: $CSRF" \
  -d '{"status":"done"}'
```

## Example: a caregiver reading a scope they were not granted

```bash
curl -s -b caregiver-jar.txt http://127.0.0.1:8000/api/patients/PATIENT_ID/symptoms
# 403 {"detail": "You do not have access to this record."}
```

The denial is written to the audit trail with the actor, the scope and the outcome.
