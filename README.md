# FrostCare

Winter-aware support for people in cancer treatment: treatment days, symptoms, care instructions, a winter readiness checklist, consent-based family access, and a clinician view. Built for the 12 Days of AI hackathon, track AI for People.

FrostCare is a coordination and comprehension tool. It does not diagnose, prescribe, monitor emergencies or replace a care team.

## What is in it

- **Patient app** (English and Arabic): dashboard with the next treatment day and weather, symptom journal with severity 0-10, treatment calendar with preparation checklists, care tasks, care instructions with an AI plain-language explanation, winter readiness checklist, care circle (invite a caregiver, choose what they can see), notifications, settings.
- **Caregiver portal**: the patients who have invited you, each card showing only the scopes they granted. Anything not granted reads "Not shared with you" and the API refuses it with a 403.
- **Clinician portal**: assigned patients only, patient overview with symptom history, review of individual entries, follow-ups, escalations, the audit trail for that patient, and authoring care instructions.
- **AI Care Explainer**: turns a clinician's instruction into a plain-language summary, glossary, checklist, unclear statements and questions for the care team, in the reader's language. Runs in a clearly labelled demo mode by default; a real provider adapter exists and is tested against a stub.
- **Offline tolerance**: symptom entries save on the device and upload when the connection returns; a PWA shell caches the app.

## Screenshots

| | |
| --- | --- |
| ![Patient dashboard](docs/images/01-patient-dashboard.png) | ![Symptom journal](docs/images/02-symptom-journal.png) |
| **Patient dashboard** - the next treatment day, the weather that affects travel, and what the plan asks of you today. | **Symptom journal** - what the patient records, with a 0-10 severity scale. FrostCare does not interpret entries. |
| ![Treatment calendar](docs/images/03-treatment-calendar.png) | ![Winter readiness](docs/images/04-winter-readiness.png) |
| **Treatment calendar** - each visit with its preparation checklist. | **Winter readiness** - practical checks for cold-weather treatment days, saved as you tick. |
| ![AI explainer](docs/images/05-ai-explainer.png) | ![Arabic dashboard](docs/images/06-arabic-dashboard.png) |
| **AI Care Explainer** - the clinician's original text beside a plain-language version, with the demo label and the safety checks. | **Arabic dashboard** - the whole interface flips to RTL with Arabic-Indic numerals. |
| ![Caregiver portal](docs/images/07-caregiver-portal.png) | ![Clinician portal](docs/images/08-clinician-portal.png) |
| **Caregiver portal** - only the scopes the patient granted; everything else says "Not shared with you". | **Clinician portal** - assigned patients only, with last entry and open-record state. |
| ![Clinician patient record](docs/images/09-clinician-patient.png) | |
| **Clinician record** - symptom history with review, the audit trail, and collapsed follow-up and escalation rows. | |

## Quick start (clean checkout, no prior state)

Prerequisites: Python 3.10 or newer, Node 18 or newer.

```bash
# 1. Backend dependencies
python3 -m venv .venv
./.venv/bin/pip install -r backend/requirements.txt

# 2. Run
cd backend
../.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The built frontend is included in `frontend/dist`, so there is no Node step to run the app. To change the interface, rebuild it:

```bash
cd frontend
npm install
npm run build
```

Open <http://127.0.0.1:8000>. On the first start the backend creates `backend/frostcare.db`, applies all migrations, and seeds the demo data. There is no separate migration or seed step. If you want a fresh start, delete `backend/frostcare.db` and restart.

Interactive API documentation: <http://127.0.0.1:8000/api/docs>.

### Demo accounts

All accounts use the password `FrostCare-Demo-2027`.

| Role | Email | What you see |
| --- | --- | --- |
| Patient | `patient@demo.frostcare.app` | Amina Haddad, English. Her record has symptoms, appointments, tasks, instructions and readiness items. |
| Caregiver | `caregiver@demo.frostcare.app` | Youssef Haddad, Amina's caregiver, Arabic UI. Has three of five scopes granted, so the other two show "Not shared with you". |
| Clinician | `clinician@demo.frostcare.app` | Dr. Laila Mansour. Two patients: Amina and Karim Fouad (assigned). Salma Nabil exists but is unassigned, so she is absent from the list and her record URL returns 403. |
| Patient | `karim@demo.frostcare.app` | Karim Fouad, Arabic UI, second patient on the clinician's list. |
| Patient | `salma@demo.frostcare.app` | Salma Nabil, Arabic UI, deliberately unassigned. |

The language switch in the header changes the whole interface, including numerals (Arabic-Indic digits in Arabic) and layout direction.

### Frontend development with hot reload

```bash
cd frontend
npm run dev     # http://127.0.0.1:5173, proxies /api to 127.0.0.1:8000
```

Run the backend on port 8000 in another shell as above.

## Tests

```bash
# Backend: 49 tests
cd backend && ../.venv/bin/pytest -q

# Frontend: 7 tests (Vitest + React Testing Library)
cd frontend && npm test

# Types and production build
cd frontend && npx tsc --noEmit && npm run build
```

The frontend tests cover what actually broke during the build: numeral formatting and direction per language, the readiness toggle saving immediately including its failure path, consent scopes rendering as "Not shared with you", and a caregiver marking a shared task done.

## AI Care Explainer modes

- **Demo (default)**: no API key configured, so the explainer uses a deterministic rule-based simplifier and every surface labels the output as demo. The badge, banner and footer all say so.
- **Live**: set `AI_PROVIDER` and `AI_API_KEY` (see `.env.example`). The adapter supports OpenAI-compatible endpoints, Anthropic and Gemini. A live provider failure returns 502 and is recorded as a failed explanation; it never silently falls back to demo output.

Every explanation is validated before it is stored (see [docs/CLINICAL-SAFETY.md](docs/CLINICAL-SAFETY.md)) and the source text is always carried with it.

## Configuration

Copy `.env.example` to `backend/.env` and edit. Nothing is required for the demo. The important variables: `DATABASE_URL`, `AI_PROVIDER`, `AI_API_KEY`, `AI_MODEL`, `WEATHER_PROVIDER`, `COOKIE_SECURE`, `SEED_DEMO_DATA`, `ALLOWED_ORIGINS`.

Set `COOKIE_SECURE=true` and serve over HTTPS in any real deployment.

## Project layout

```
backend/
  app/
    main.py            app factory, security headers, SPA serving
    models.py          18 SQLAlchemy tables
    schemas.py         request and response models
    config.py          settings from environment
    security.py        Argon2 hashing, session and CSRF tokens, password rules
    deps.py            session resolution, role dependencies
    services/          access control, audit, sessions, rate limit, readiness, weather
    routers/           auth, patients, symptoms, appointments, tasks, instructions,
                       caregivers, clinicians, notifications, sync
    ai/                provider adapters, safety validator, demo simplifier
    seed.py            demo data
  alembic/             migrations
  tests/               49 pytest tests
frontend/
  src/pages/           patient screens, caregiver portal, clinician portal
  src/i18n/            English and Arabic strings, numeral helpers
  src/test/            Vitest setup and tests
docs/                  architecture, security, clinical safety, API
```

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) - how it is put together and why
- [docs/SECURITY.md](docs/SECURITY.md) - threat model and controls
- [docs/CLINICAL-SAFETY.md](docs/CLINICAL-SAFETY.md) - what the AI may and may not do
- [docs/API.md](docs/API.md) - endpoints, authorization and errors

## Known limitations

- Not validated for clinical use. Every threshold and every safety rule needs oncology review before real patients use it.
- The AI explainer's demo mode is a rule-based simplifier, not a language model. It is honest about that in the UI.
- No Docker or compose file yet, and no CI. The demo runs from the commands above.
- SQLite only. The schema and queries are portable, but nothing has been run against Postgres.
- Weather comes from Open-Meteo for the patient's saved city; if the city is unknown the card says so instead of inventing a forecast.
- Notifications are in-app only. There is no email or push delivery.
- The audit trail is append-only at the application level; nothing prevents a database administrator from editing it.
