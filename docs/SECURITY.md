# Security

FrostCare holds oncology records, family relationships and clinician notes. This document states what it protects, from whom, and with which control. It is written for a reviewer, not for marketing.

## Assets

1. Patient clinical content: symptoms, treatment days, care instructions, readiness state, caregiver notes.
2. Identity: passwords, sessions, the mapping between a person and a patient record.
3. Consent state: which caregiver may see which scope of which patient.
4. Clinician assignments: who is allowed to open which record.
5. The audit trail itself, because it is the record of who touched what.
6. AI provider credentials, if a live provider is configured.

## Actors

- An unauthenticated visitor.
- A signed-in patient, caregiver or clinician acting normally.
- A signed-in user attempting horizontal escalation: a caregiver reading a patient who did not invite them, a clinician opening an unassigned record, a patient opening someone else's id.
- A signed-in user attempting vertical escalation: a caregiver calling a clinician-only endpoint.
- A network attacker: CSRF, session fixation, cookie theft, header injection.
- A malicious or careless operator of the AI provider, and a model that invents content.

## Threat model and controls

| Threat | Control | Where |
| --- | --- | --- |
| Credential stuffing against the login form | Per-email and per-IP attempt counting in a sliding window, then a lockout with a retry-after; every failure is audited | `services/rate_limit.py`, `login_attempts` table |
| Password guessing offline after a database leak | Argon2id with tuned memory and time cost, per-hash salt, rehash on login when parameters change | `security.hash_password` |
| Weak or reused passwords at signup | A minimum length, at least one letter and one digit, a rejection of the email, the email's local part and the name, and a common-password blocklist | `security.validate_password` |
| Session theft | Session token is 32 random bytes, stored only as a SHA-256 digest; cookie is `HttpOnly`, `SameSite=Lax`, `Secure` when `COOKIE_SECURE=true`; 12-hour expiry; logout revokes the row; password change revokes every other session | `services/sessions.py` |
| CSRF on state-changing requests | Double-submit token: a random token in a readable cookie, a matching hash on the session row, and an `X-CSRF-Token` header compared with `secrets.compare_digest` on every non-GET request | `deps.get_auth_context` |
| Session fixation | The session row is created at login with a fresh token; there is no pre-login session to fixate | `sessions.start_session` |
| Horizontal escalation, caregiver | Every patient-scoped read and write resolves through `access.require_patient_access`, which requires an active relationship and a granted consent for that exact scope. Denial returns 403 and writes an audit row | `services/access.py` |
| Horizontal escalation, clinician | Requires an active `clinician_assignments` row. The list endpoint returns assigned patients only, and any other patient id returns 403 with a deny audit row | `services/access.py`, `routers/clinicians.py` |
| Horizontal escalation, patient | A patient id that is not the actor's own is refused by the same function; only self routes bypass it | `services/access.py` |
| Vertical escalation | Role dependencies (`PatientUser`, `CaregiverUser`, `ClinicianUser`) gate every router that is role-specific; a caregiver calling a clinician endpoint gets 403 before any record is loaded | `deps.py` |
| Consent revoked but still cached in the client | Authorization is re-evaluated per request from the database. Revocation flips the consent row and the next request fails, whatever the client still displays | `access.consent_granted` |
| Reading another patient's audit trail | `GET /api/clinician/patients/{id}/audit` requires an active assignment; a patient can read only their own audit | `routers/clinicians.py`, `routers/patients.py` |
| XSS | React escapes by default; no `dangerouslySetInnerHTML` anywhere; a strict CSP (`script-src 'self'`, no `unsafe-eval`) is set on every response | `main.SECURITY_HEADERS` |
| Clickjacking | `X-Frame-Options: DENY` and `frame-ancestors 'none'` | same |
| MIME confusion | `X-Content-Type-Options: nosniff` | same |
| Referrer leakage of record ids | `Referrer-Policy: no-referrer` | same |
| Over-broad CORS | An explicit origin list, credentials allowed only for those origins, and only the headers the app sends | `main.py` |
| Enumeration through error messages | One message for any authorization failure, one for any login failure, and validation errors that name the field but not the record | routers, `main` handlers |
| Database constraint leakage | `IntegrityError` is mapped to a generic 409 instead of surfacing SQL | `main.integrity_error_handler` |
| AI provider key exposure | The key lives in the backend environment only; the client never sees it, and `/api/health` reports the mode and model name, never the key | `config.py`, `ai/service.py` |
| Prompt injection through an instruction body | The instruction is data: the system prompt fixes the output shape, and the validator rejects output that adds advice, changes a dose, or classifies urgency | `ai/safety.py` |
| Secrets in the repository | `.env` is ignored; `.env.example` carries placeholders only; no key is committed and the demo needs none | repo root |
| Malicious file upload | Not applicable: the app accepts no file uploads | - |

## Record-level authorization matrix

| Scope | Patient (own) | Caregiver (granted) | Clinician (assigned) |
| --- | --- | --- | --- |
| appointments | yes | `appointments` consent | yes |
| symptoms | yes | `symptoms` consent | yes, plus review |
| tasks | yes | `tasks` consent | yes |
| care_instructions | yes | `care_instructions` consent | yes, plus authoring |
| caregiver notes | yes | `notes` consent, write allowed | no |
| audit trail | own | no | assigned patient |
| clinician notes and follow-ups | no | no | assigned patient |
| assignments, escalations | no | no | yes |

## What revoking a consent scope does

`PATCH /api/caregivers/{id}/consent` sets `granted=false` and stamps `revoked_at`. From the next request on, every endpoint that maps to that scope returns 403 for that caregiver, the caregiver's patient list stops including the scope in its response, and the portal renders "Not shared with you". Revoking the whole relationship also flips its status to revoked, which ends access to every scope, including notes. Both actions are audited with the actor, the relationship and the timestamp.

## What the audit trail records

Every row in `audit_events` carries: the actor's user id and role, the action (`auth.login`, `caregiver.consent`, `clinician.patient_view`, `symptom.review`, `ai.explain`, `access.symptoms` and so on), the resource type and id, the outcome (`allow` or `deny`), the request's client IP and user agent, a JSON details field, and the timestamp. Denials are recorded with the same weight as successes. Patients can read their own trail; clinicians can read the trail of an assigned patient; nobody can edit a row through the API.

## Deployment posture

- `COOKIE_SECURE=true` and HTTPS are required outside localhost. The app sets HSTS only when that flag is on.
- The default database is a local SQLite file; in any shared deployment use a database with its own access control and encrypted backups.
- The app logs to stdout and keeps no separate access log; put it behind a proxy that logs requests.
- Rate limiting is in the database, so it works across processes but adds a write per login attempt. It covers login only, not the whole API.

## Known gaps

- No multi-factor authentication. A real deployment holding oncology records should add it for clinicians at minimum.
- No account recovery flow: a forgotten password has no self-service reset, because email delivery is out of scope for this build.
- No encryption at rest inside the application; it relies on the database and disk layer.
- Rate limiting covers login only. There is no general per-user API quota.
- The audit trail is append-only by convention. A database administrator could edit it; there is no hash chain or external sink.
- No dependency scanning or CI pipeline yet.
- The CSP allows `'unsafe-inline'` for styles because the build emits inline style attributes for progress widths. Scripts are strict.
