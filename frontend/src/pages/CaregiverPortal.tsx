import { useCallback, useEffect, useState } from "react";
import { api, type Appointment, type Instruction, type Relationship, type Symptom, type Task } from "../api";
import { useI18n } from "../i18n";
import { Badge, Button, Card, EmptyState, Field, SectionTitle, Spinner, Textarea, useToast } from "../components/ui";

interface Note {
  id: string;
  body: string;
  created_at: string;
}

interface PatientBundle {
  relationship: Relationship;
  appointments: Appointment[];
  symptoms: Symptom[];
  instructions: Instruction[];
  tasks: Task[];
  notes: Note[];
}

const SCOPE_ORDER = ["appointments", "symptoms", "tasks", "care_instructions", "notes"] as const;

export function CaregiverPortal() {
  const { t, lang, n } = useI18n();
  const toast = useToast();
  const [bundles, setBundles] = useState<PatientBundle[] | null>(null);
  const [noteDraft, setNoteDraft] = useState<{ patientId: string; body: string } | null>(null);

  const load = useCallback(async () => {
    const links = await api.get<Relationship[]>("/caregivers/patients");
    const loaded = await Promise.all(
      links.map(async (relationship) => {
        const id = relationship.patient_user_id;
        const [appointments, symptoms, instructions, tasks, notes] = await Promise.all([
          api.get<Appointment[]>(`/patients/${id}/appointments`).catch(() => []),
          api.get<Symptom[]>(`/patients/${id}/symptoms`).catch(() => []),
          api.get<Instruction[]>(`/patients/${id}/instructions`).catch(() => []),
          api.get<Task[]>(`/patients/${id}/tasks`).catch(() => []),
          api.get<Note[]>(`/patients/${id}/caregiver-notes`).catch(() => []),
        ]);
        return { relationship, appointments, symptoms, instructions, tasks, notes };
      }),
    );
    setBundles(loaded);
  }, []);

  useEffect(() => { void load(); }, [load]);

  async function complete(patientId: string, task: Task) {
    await api.patch(`/patients/${patientId}/tasks/${task.id}`, { status: "done" });
    toast.push(t("tasks.completed"), "success");
    void load();
  }

  async function saveNote(patientId: string) {
    if (!noteDraft?.body.trim()) return;
    await api.post(`/patients/${patientId}/caregiver-notes`, { body: noteDraft.body });
    toast.push(t("care.notes"), "success");
    setNoteDraft(null);
    void load();
  }

  if (!bundles) return <Spinner label={t("common.loading")} />;

  const fmt = (iso: string) =>
    new Date(iso).toLocaleString(lang === "ar" ? "ar-EG" : "en-GB", {
      day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
    });

  return (
    <div className="space-y-5">
      <header>
        <h1 className="display text-2xl font-semibold text-ink-900">{t("care.patients")}</h1>
        <p className="mt-1 text-sm text-ink-500">{t("care.accessNote")}</p>
      </header>

      {bundles.length === 0 ? <EmptyState title={t("care.empty")} body={t("care.accessNote")} /> : null}

      {bundles.map(({ relationship, appointments, symptoms, instructions, tasks, notes }) => {
        const granted = SCOPE_ORDER.filter((scope) =>
          relationship.consents.some((consent) => consent.scope === scope && consent.granted),
        );
        const can = (scope: string) => granted.includes(scope as (typeof SCOPE_ORDER)[number]);
        const next = appointments.find((appointment) => appointment.status === "scheduled");
        const open = tasks.filter((task) => task.status === "pending");

        return (
          <Card key={relationship.id}>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="font-semibold text-ink-900">
                  {lang === "ar" ? relationship.patient_name : relationship.patient_name}
                </h2>
                <p className="mt-0.5 text-xs text-ink-500">{relationship.relationship_label}</p>
              </div>
              <div className="flex flex-wrap items-center gap-1.5">
                <Badge tone="success">{t("care.consentActive")}</Badge>
                {granted.map((scope) => (
                  <Badge key={scope} tone="neutral">{t(`care.scopes.${scope}`)}</Badge>
                ))}
              </div>
            </div>

            <div className="mt-4 grid gap-4 lg:grid-cols-2">
              <section>
                <SectionTitle title={t("appointments.upcoming")} />
                {can("appointments") ? (
                  next ? (
                    <div className="rounded-xl bg-frost-100/70 p-3">
                      <p className="text-sm font-medium text-ink-900">
                        {lang === "ar" && next.title_ar ? next.title_ar : next.title}
                      </p>
                      <p className="mt-0.5 text-xs text-ink-500 tnum">{fmt(next.starts_at)}</p>
                      {next.preparation_checklist.length > 0 ? (
                        <p className="mt-1 text-xs text-ink-500">
                          {t("appointments.preparation")}: {n(next.preparation_checklist.filter((item) => item.done).length)} / {n(next.preparation_checklist.length)}
                        </p>
                      ) : null}
                    </div>
                  ) : (
                    <p className="text-sm text-ink-500">{t("dashboard.noUpcoming")}</p>
                  )
                ) : (
                  <p className="text-sm text-ink-400">{t("care.notShared")}</p>
                )}
              </section>

              <section>
                <SectionTitle title={t("dashboard.recentSymptoms") + " · " + t("symptoms.severity") + " 0-10"} />
                {can("symptoms") ? (
                  symptoms.length === 0 ? (
                    <p className="text-sm text-ink-500">{t("dashboard.noSymptoms")}</p>
                  ) : (
                    <ul className="space-y-1.5">
                      {symptoms.slice(0, 3).map((entry) => (
                        <li key={entry.id} className="flex items-center gap-2 text-sm">
                          <span className="min-w-0 flex-1 truncate text-ink-800">
                            {lang === "ar" && entry.name_ar ? entry.name_ar : entry.name}
                          </span>
                          <span className="flex h-1.5 w-16 overflow-hidden rounded-full bg-ink-100" aria-hidden="true">
                            <span className="bg-ember-500" style={{ width: `${entry.severity * 10}%` }} />
                          </span>
                          <span className="w-6 text-end text-xs font-semibold text-ink-600 tnum">{n(entry.severity)}/{n(10)}</span>
                        </li>
                      ))}
                    </ul>
                  )
                ) : (
                  <p className="text-sm text-ink-400">{t("care.notShared")}</p>
                )}
              </section>

              <section>
                <SectionTitle title={t("tasks.title")} />
                {can("tasks") ? (
                  open.length === 0 ? (
                    <p className="text-sm text-ink-500">{t("dashboard.noTasks")}</p>
                  ) : (
                    <ul className="divide-y divide-ink-200/60">
                      {open.map((task) => (
                        <li key={task.id} className="flex items-center justify-between gap-2 py-2">
                          <span className="min-w-0 truncate text-sm text-ink-800">
                            {lang === "ar" && task.title_ar ? task.title_ar : task.title}
                          </span>
                          <Button variant="ghost" onClick={() => void complete(relationship.patient_user_id, task)}>
                            {t("tasks.markDone")}
                          </Button>
                        </li>
                      ))}
                    </ul>
                  )
                ) : (
                  <p className="text-sm text-ink-400">{t("care.notShared")}</p>
                )}
              </section>

              <section>
                <SectionTitle title={t("instructions.title")} />
                {can("care_instructions") ? (
                  instructions.length === 0 ? (
                    <p className="text-sm text-ink-500">{t("instructions.noInstructions")}</p>
                  ) : (
                    <ul className="space-y-1.5">
                      {instructions.map((instruction) => (
                        <li key={instruction.id}>
                          <details className="rounded-lg border border-ink-200 px-3 py-2">
                            <summary className="cursor-pointer text-sm font-medium text-ink-800">{lang === "ar" && instruction.title_ar ? instruction.title_ar : instruction.title}</summary>
                            <p className="mt-2 whitespace-pre-line text-xs leading-6 text-ink-600">{lang === "ar" && instruction.body_text_ar ? instruction.body_text_ar : instruction.body_text}</p>
                          </details>
                        </li>
                      ))}
                    </ul>
                  )
                ) : (
                  <p className="text-sm text-ink-400">{t("care.notShared")}</p>
                )}
              </section>
            </div>

            <div className="mt-4">
              <SectionTitle
                title={t("care.notes")}
                action={
                  can("notes") ? (
                    <Button variant="secondary" onClick={() => setNoteDraft({ patientId: relationship.patient_user_id, body: "" })}>
                      {t("care.addNote")}
                    </Button>
                  ) : null
                }
              />
              {can("notes") ? (
                notes.length === 0 ? (
                  <p className="text-sm text-ink-500">{t("care.noNotes")}</p>
                ) : (
                  <ul className="space-y-1.5">
                    {notes.slice(0, 3).map((note) => (
                      <li key={note.id} className="rounded-lg bg-frost-100/60 px-3 py-2 text-sm text-ink-700">
                        {note.body}
                        <span className="ms-2 text-xs text-ink-400 tnum">{fmt(note.created_at)}</span>
                      </li>
                    ))}
                  </ul>
                )
              ) : (
                <p className="text-sm text-ink-400">{t("care.notShared")}</p>
              )}

              {noteDraft?.patientId === relationship.patient_user_id ? (
                <div className="mt-2 space-y-2 rounded-xl border border-ink-200 p-3">
                  <Field label={t("care.notes")} htmlFor={`note-${relationship.id}`}>
                    <Textarea id={`note-${relationship.id}`} value={noteDraft.body} onChange={(event) => setNoteDraft({ ...noteDraft, body: event.target.value })} />
                  </Field>
                  <div className="flex justify-end gap-2">
                    <Button variant="secondary" onClick={() => setNoteDraft(null)}>{t("common.cancel")}</Button>
                    <Button onClick={() => void saveNote(relationship.patient_user_id)}>{t("common.save")}</Button>
                  </div>
                </div>
              ) : null}
            </div>
          </Card>
        );
      })}
    </div>
  );
}
