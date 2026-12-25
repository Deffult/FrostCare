# Architecture

FrostCare is a single Python service with a compiled React client. The backend owns every rule; the frontend mirrors those rules for the interface and never decides access on its own.

## Stack

| Layer | Choice | Why |
| --- | --- | --- |
| HTTP | FastAPI | Typed request and response models, OpenAPI for free, dependency injection for the authorization checks. |
| Data | SQLAlchemy 2.0 over SQLite | The brief asks for 15 tables; SQLite keeps a demo self-contained. Nothing in the queries is SQLite-specific. |
| Migrations | Alembic | Five migrations so far, applied automatically at start so a clean checkout needs no manual step. |
| Auth | Server-side sessions in a table, Argon2id password hashing | Sessions can be revoked server-side, which a bare JWT cannot without extra machinery. |
| Client | React 18, TypeScript, Vite, Tailwind with a custom token layer | Fast builds, and a design system that is not the default Tailwind look. |
| Client state | Small hooks over a typed `api` helper | The app is small enough that a cache layer would add more concepts than it removes. |
| Tests | pytest, Vitest with React Testing Library | Same split as the code. |

## Layers

```
backend/app
  main.py         app assembly: CORS, security headers, routers, SPA fallback
  routers/        HTTP surface only: parse, authorize, delegate, audit
  services/       rules that outlive one request: access, sessions, audit,
                  rate limiting, readiness, weather
  ai/             provider adapters, the safety validator, the demo simplifier
  models.py       SQLAlchemy tables
  schemas.py      Pydantic request and response contracts
  security.py     hashing, tokens, password policy
```

Routers do not contain policy. Access decisions go through `services/access.py`, and every state change writes an audit row through `services/audit.py`. That is what keeps the three roles consistent: there is one place where "may this actor read this scope of this patient" is answered.

## Data model

Eighteen tables: the fifteen from the brief, plus three the security and offline work needed.

Identity and access: `users`, `sessions`, `login_attempts`, `patient_profiles`, `caregiver_relationships`, `patient_consents`, `clinician_assignments`.

Clinical content: `symptom_entries`, `treatment_appointments`, `care_tasks`, `care_instructions`, `ai_explanations`, `weather_snapshots`, `readiness_plans`, `notifications`.

Support: `audit_events`, `sync_events`, `caregiver_notes`, `follow_ups`.

Bilingual fields sit on the record rather than in a translation table: `users.name_ar`, `treatment_appointments.title_ar` and `location_ar`, `symptom_entries.name_ar`, `care_tasks.title_ar`, `care_instructions.title_ar` and `body_text_ar`. A translation table would let a record exist in one language only, which is exactly the bug that put Arabic text in the English clinician portal. With paired columns the seed and the API both require the pair, and the views pick by language. Free text a person types (a symptom note, a caregiver note) is never machine translated.

## Request lifecycle

1. The client calls `/api/...` with the session cookie and, for any write, an `X-CSRF-Token` header copied from the readable CSRF cookie.
2. `deps.get_auth_context` resolves the session row by token hash, checks expiry and revocation, and loads the user. A write without a matching CSRF token is rejected here.
3. The router's dependency checks the role. Then `access.require_patient_access` checks the record: patient self, caregiver with a granted scope on an active relationship, or clinician with an active assignment.
4. The handler does the work and writes an audit row.
5. Errors are normalized: 403 for authorization, 409 for a uniqueness conflict, 422 for validation, 502 for an upstream provider failure.

## Authorization

One function decides, and the three roles are deliberately not symmetric:

- A patient reaches only their own record.
- A caregiver reaches a patient only through an active relationship and only for scopes with a granted consent row. Revoking a scope removes access at the API on the next request; the interface merely reflects it.
- A clinician reaches a patient only while an active assignment row exists. Unassignment is immediate and audited.

Denials write an audit row with `outcome=deny`, so probing a record leaves a trace.

## The AI Care Explainer

```
instruction (title, body_text, language)
   -> provider.explain()            demo simplifier or a live adapter
   -> safety.apply_envelope()       attach labels, disclaimer, source text
   -> safety.validate_output()      nine checks, each producing a flag
   -> status = needs_review | ok
   -> ai_explanations row           output, flags, provider, model, latency
```

The adapter interface is one method returning `ProviderResult`. Three live adapters (OpenAI-compatible, Anthropic, Gemini) and one demo adapter implement it. The service picks by configuration; `AI_PROVIDER=auto` means live when a key exists, demo otherwise. A live failure is recorded with `status="error"` and raised to the router, which returns 502. It is never replaced with demo output, because that would present a mock answer as a real model response.

The demo simplifier is deterministic: it splits the instruction into sentences, rewrites a fixed vocabulary of clinical terms, extracts times, doses and items into a checklist, and lists statements that refer to information outside the instruction. It preserves every dose and time verbatim, because the validator fails it if it does not.

## Weather

`services/weather.py` calls Open-Meteo for the patient's saved coordinates, caches a snapshot, and returns a winter-relevant summary: temperature, wind chill, precipitation and a plain readiness hint. If the city is unknown or the provider is disabled, the response says the weather is unavailable. The client shows that state; it does not invent a forecast.

## Offline tolerance

Symptom entries are the one thing a patient may need to record without a connection. The client writes a pending entry to IndexedDB with a client-generated id, then posts to `/api/sync/symptoms`. The server upserts on that id, so a retry is idempotent, and returns the accepted ids plus a server timestamp. The client clears the queue for those ids. A service worker caches the app shell so the journal opens offline; API reads are network-first and fall back to the last response.

## Internationalization

`src/i18n` holds one typed dictionary per language and a provider exposing `t`, `n`, `pct`, `lang` and `dir`. `n` and `pct` are the only ways numbers reach the screen: English uses Latin digits, Arabic uses Arabic-Indic digits with the Arabic percent sign. Direction is set on `<html>`, and the layout uses logical properties (`ms-`, `me-`, `text-end`) so it mirrors without a second stylesheet. Dates go through `Intl` with `ar-EG` or `en-GB`.

## Trade-offs taken deliberately

- **The backend serves the built client.** One process to run means one command in the README and no CORS in production.
- **SQLite.** A hackathon demo should start from a clean checkout with no services. Moving to Postgres is a connection string and a migration run.
- **A working demo explainer instead of a stub that always fails.** A judge needs to see the flow work. The cost is that the demo output is rule-based; the UI says so everywhere, and the live adapters are real code tested against a fake transport.
- **No client-side authorization.** Hiding a button is a convenience; the API check is the control.
