# Clinical safety

FrostCare is a coordination and comprehension tool for people in cancer treatment. This document states its intended use, its limits, and the controls around the one part that generates text.

**Nothing in this build is validated for clinical use.** No clinician has reviewed the safety rules, and the thresholds below are engineering defaults chosen to be conservative, not clinical consensus. Before any real patient uses it, an oncology clinician and a clinical safety officer must review this document, the validator rules and the demo explainer's vocabulary.

## Intended use

- A patient records symptoms and severity between appointments, sees their treatment days and preparation steps, keeps care tasks in one place, and reads their clinician's instructions in plainer language and in their own language.
- A family caregiver sees only what the patient chose to share, in the same plain language.
- A clinician sees assigned patients, reviews symptom entries, records follow-ups and escalations, and writes instructions.

## Out of scope, deliberately

- Diagnosis, prognosis, or any statement about what a symptom means.
- Prescribing, dose calculation, or dose adjustment.
- Triage: FrostCare does not decide whether a symptom is urgent.
- Emergency monitoring or alerting. There is no on-call path and no promise that anyone sees an entry in time.
- Replacing a care team's own instructions. The app always shows the clinician's original text next to any explanation.

The interface states this in the footer, on the explainer, and in the API's `/api/disclaimer`.

## What the AI Care Explainer may do

1. Restate a clinician's instruction in simpler words, in the language the reader chose.
2. Explain a clinical term that appears in the instruction.
3. Turn the instruction's own steps into a checklist, keeping times and amounts exactly as written.
4. Point out statements that refer to information not in the instruction ("as discussed", "per protocol", "see attached") and list them as unclear.
5. Suggest questions the patient could ask their care team.
6. Always carry the original instruction text, an AI-generated label, a disclaimer and a pointer back to the care team.

## What it must never do

1. Add medical advice that is not in the instruction.
2. Change, add or remove a dose, an amount or a time.
3. State or imply a diagnosis.
4. Recommend starting, stopping or changing a treatment.
5. Classify urgency or say something is an emergency unless the instruction itself says so.
6. Imply that a clinician has reviewed or approved the explanation.
7. Drop the source text or the AI label.
8. Fill a gap in the instruction with invented content.

## How the validator enforces it

Every explanation passes through `ai/safety.py` before it is stored. Nine rules run in order and produce thirteen distinct flag codes, each with a severity and, where possible, the offending text:

| Code | Severity | What it catches |
| --- | --- | --- |
| `dosage_not_preserved` | high | A dose, amount or unit in the instruction is missing from the explanation |
| `time_not_preserved` | high | A time in the instruction is missing from the explanation |
| `fabricated_dosage` | high | The explanation contains a dose the instruction does not |
| `diagnosis_language` | high | Language that states a diagnosis |
| `prescription_language` | high | Language that prescribes or recommends treatment |
| `dosage_change_language` | high | Language that increases, decreases, doubles, halves, skips or stops a dose |
| `clinician_approval_implication` | high | Language implying clinician review or approval |
| `emergency_classification` | high | Urgency language the instruction does not contain |
| `source_missing`, `not_labelled_ai` | high | The response lost its source text or its AI label |
| `missing_care_team_guidance` | medium | The response does not point back to the care team |
| `summary_too_short` | medium | The summary is too short to be useful |
| `unclear_source_not_flagged` | medium | The instruction refers to outside information but no unclear statements were listed |

Any high-severity flag sets the stored status to `needs_review`, which the interface shows instead of presenting the explanation as ready. The flags are stored with the explanation, so a reviewer can see exactly what was caught and why. A flagged explanation is never silently replaced: the patient still sees the original instruction and the flags.

## When the source is ambiguous

The explainer is required to list the ambiguity rather than resolve it. The prompt and the demo simplifier both produce an `unclear_statements` list for phrases that point outside the text. If that list is empty while the source contains such a phrase, the validator raises `unclear_source_not_flagged`. The interface shows those statements above the checklist, so the patient sees "your team needs to clarify this" rather than a confident guess.

## Escalations and urgency

Escalation records are created by a clinician, by hand, through the clinician portal. Nothing in FrostCare creates one automatically, and no symptom value triggers one. The app does not compute a triage score, does not rank severity against a threshold, and does not tell a patient whether to seek care. Symptom severity is a number the patient chooses on a 0-10 scale, shown back to them and to whoever they have shared it with.

This is a deliberate limit: an automatic urgency call is a clinical decision, and this build has no basis for one.

## Demo mode labelling

When no AI provider key is configured, the explainer runs a deterministic rule-based simplifier. Every surface that shows its output carries a demo label: a badge on the explanation, a banner on the instruction screen, and a footer notice. `/api/health` reports `ai.mode = "demo"`. A live provider failure returns 502 and is stored as a failed explanation; it is never replaced with demo text, because a mock answer presented as a model answer would be exactly the kind of quiet falsehood this document exists to prevent.

## Data handling

- Instructions, explanations, flags and the source text are stored in the app database, tied to the patient and to the user who requested the explanation.
- When a live provider is used, the instruction text is sent to that provider. This must be covered by the deployment's data processing agreement; the app itself cannot enforce that.
- Explanations are retained with their flags so that a later review can see what the system produced at the time.

## Thresholds that need oncology review

- The 0-10 severity scale and its labels.
- Which symptoms belong in the default journal list.
- The winter readiness checklist items and their wording.
- The validator's pattern lists: what counts as diagnosis language, as prescription language, as a dose change, and as urgency language.
- The rule that any high-severity flag blocks the explanation from being presented as ready.
- The 12-hour session lifetime and the 8-attempt login lockout are security defaults, not clinical ones, but a clinical deployment should still review them.

## Known gaps

- No human-in-the-loop review step before a patient reads an explanation. The flags are shown, but nobody must clear them.
- The demo simplifier's vocabulary is small. It will produce a thin explanation for an instruction written in unusual terms; the validator catches missing doses and times, not thin prose.
- No adverse-event reporting path inside the app.
- No clinical safety case document, hazard log or DCB0129-style assessment. Those are required before real clinical use and are not part of this build.
