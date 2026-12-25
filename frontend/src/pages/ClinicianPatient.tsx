import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type ClinicianPatientDetail, type Symptom } from "../api";
import { useI18n } from "../i18n";
import { Badge, Button, Card, EmptyState, Field, Input, Modal, SectionTitle, Spinner, Textarea, useToast } from "../components/ui";

interface AuditRow {
  id: string;
  action: string;
  actor_role: string | null;
  outcome: string;
  created_at: string;
  details: Record<string, unknown>;
}

export function ClinicianPatient() {
  const { patientId = "" } = useParams();
  const { t, lang, n } = useI18n();
  const toast = useToast();
  const [detail, setDetail] = useState<ClinicianPatientDetail | null>(null);
  const [audit, setAudit] = useState<AuditRow[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [review, setReview] = useState<{ symptom: Symptom; note: string } | null>(null);
  const [followUp, setFollowUp] = useState({ summary: "", due_at: "" });
  const [escalation, setEscalation] = useState({ label: "", reason: "", action_taken: "" });
  const [instruction, setInstruction] = useState({ title: "", body_text: "", language: "en" as "en" | "ar" });
  const [panel, setPanel] = useState<"followUp" | "escalation" | "instruction" | null>(null);

  const load = useCallback(async () => {
    try {
      const [payload, auditRows] = await Promise.all([
        api.get<ClinicianPatientDetail>(`/clinician/patients/${patientId}`),
        api.get<AuditRow[]>(`/clinician/patients/${patientId}/audit`).catch(() => []),
      ]);
      setDetail(payload);
      setAudit(auditRows);
    } catch {
      setError(t("errors.forbidden"));
    }
  }, [patientId, t]);

  useEffect(() => { void load(); }, [load]);

  const fmt = (iso: string) =>
    new Date(iso).toLocaleString(lang === "ar" ? "ar-EG" : "en-GB", {
      day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
    });

  async function submitReview(event: React.FormEvent) {
    event.preventDefault();
    if (!review) return;
    await api.post(`/clinician/patients/${patientId}/symptoms/${review.symptom.id}/review`, { note: review.note || null });
    toast.push(t("clinician.reviewed"), "success");
    setReview(null);
    void load();
  }

  async function submitFollowUp(event: React.FormEvent) {
    event.preventDefault();
    await api.post(`/clinician/patients/${patientId}/follow-ups`, {
      summary: followUp.summary,
      due_at: followUp.due_at ? new Date(followUp.due_at).toISOString() : null,
    });
    toast.push(t("clinician.addFollowUp"), "success");
    setPanel(null);
    setFollowUp({ summary: "", due_at: "" });
    void load();
  }

  async function submitEscalation(event: React.FormEvent) {
    event.preventDefault();
    await api.post(`/clinician/patients/${patientId}/escalations`, escalation);
    toast.push(t("clinician.escalation"), "success");
    setPanel(null);
    setEscalation({ label: "", reason: "", action_taken: "" });
    void load();
  }

  async function submitInstruction(event: React.FormEvent) {
    event.preventDefault();
    await api.post(`/patients/${patientId}/instructions`, instruction);
    toast.push(t("instructions.created"), "success");
    setPanel(null);
    setInstruction({ title: "", body_text: "", language: "en" });
    void load();
  }

  async function closeFollowUp(id: string) {
    await api.patch(`/clinician/follow-ups/${id}`, {});
    void load();
  }

  if (error) return <EmptyState title={error} />;
  if (!detail) return <Spinner label={t("common.loading")} />;

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <Link to="/clinician" className="text-xs font-semibold text-brand-700 hover:underline">← {t("clinician.title")}</Link>
          <h1 className="display mt-1 text-2xl font-semibold text-ink-900">{detail.user.full_name}</h1>
          <p className="mt-1 text-sm text-ink-500">
            {detail.patient?.treatment_context ?? "—"} · {detail.patient?.treatment_phase ?? "—"}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setPanel("followUp")}>{t("clinician.addFollowUp")}</Button>
          <Button variant="secondary" onClick={() => setPanel("escalation")}>{t("clinician.escalation")}</Button>
          <Button onClick={() => setPanel("instruction")}>{t("instructions.addInstruction")}</Button>
        </div>
      </header>

      <div className="grid gap-4 lg:grid-cols-[1.4fr_1fr]">
        <div className="space-y-4">
          <Card>
            <SectionTitle title={t("clinician.symptoms")} />
            {detail.symptoms.length === 0 ? (
              <p className="text-sm text-ink-500">{t("clinician.noSymptoms")}</p>
            ) : (
              <ul className="divide-y divide-ink-200/60">
                {detail.symptoms.slice(0, 10).map((entry) => (
                  <li key={entry.id} className="flex items-center gap-3 py-2">
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-ink-900">{entry.name}</p>
                      <p className="text-xs text-ink-500 tnum">{fmt(entry.onset_at)}{entry.clinician_review_note ? ` · ${entry.clinician_review_note}` : ""}</p>
                    </div>
                    <span className="w-8 text-end text-sm text-ink-700 tnum">{n(entry.severity)}/{n(10)}</span>
                    {entry.clinician_reviewed_at ? (
                      <Badge tone="success">{t("clinician.reviewed")}</Badge>
                    ) : (
                      <Button variant="ghost" onClick={() => setReview({ symptom: entry, note: "" })}>{t("clinician.review")}</Button>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <SectionTitle title={t("appointments.title")} />
            <ul className="divide-y divide-ink-200/60">
              {detail.appointments.slice(0, 6).map((appointment) => (
                <li key={appointment.id} className="flex items-center justify-between gap-2 py-2 text-sm">
                  <span className="text-ink-800">{lang === "ar" && appointment.title_ar ? appointment.title_ar : appointment.title}</span>
                  <span className="text-xs text-ink-500 tnum">{fmt(appointment.starts_at)}</span>
                </li>
              ))}
            </ul>
          </Card>
        </div>

        <div className="space-y-4">
          <Card>
            <SectionTitle title={t("clinician.audit")} />
            {audit.length === 0 ? (
              <p className="text-xs text-ink-400">{t("clinician.noAudit")}</p>
            ) : (
              <ul className="space-y-1 text-xs">
                {audit.slice(0, 8).map((row) => (
                  <li key={row.id} className="flex items-center justify-between gap-2">
                    <span className={row.outcome === "deny" ? "text-rose-700" : "text-ink-700"}>{row.action}</span>
                    <span className="text-ink-400 tnum">{fmt(row.created_at)}</span>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card>
            <div className="flex items-baseline justify-between gap-2">
              <p className="eyebrow">{t("clinician.followUps")}</p>
              {detail.follow_ups.length === 0 ? <span className="text-xs text-ink-400">{t("common.none")}</span> : null}
            </div>
            {detail.follow_ups.length > 0 ? (
              <ul className="mt-2 space-y-2">
                {detail.follow_ups.map((item) => (
                  <li key={item.id} className="flex items-start justify-between gap-2 text-sm">
                    <span className={item.status === "closed" ? "text-ink-400 line-through" : "text-ink-800"}>{item.summary}</span>
                    {item.status === "closed" ? (
                      <Badge tone="neutral">{t("tasks.completed")}</Badge>
                    ) : (
                      <Button variant="ghost" onClick={() => void closeFollowUp(item.id)}>{t("tasks.markDone")}</Button>
                    )}
                  </li>
                ))}
              </ul>
            ) : null}
          </Card>

          <Card>
            <div className="flex items-baseline justify-between gap-2">
              <p className="eyebrow">{t("clinician.escalation")}</p>
              {detail.escalations.length === 0 ? <span className="text-xs text-ink-400">{t("common.none")}</span> : null}
            </div>
            {detail.escalations.length > 0 ? (
              <ul className="mt-2 space-y-2">
                {detail.escalations.map((event) => (
                  <li key={event.id} className="rounded-lg bg-frost-100/60 px-3 py-2 text-sm">
                    <p className="font-medium text-ink-900">{event.label}</p>
                    <p className="text-xs text-ink-600">{event.reason}</p>
                    {event.action_taken ? <p className="text-xs text-ink-500">{event.action_taken}</p> : null}
                  </li>
                ))}
              </ul>
            ) : null}
          </Card>
        </div>
      </div>

      <Modal open={review !== null} title={t("clinician.review")} onClose={() => setReview(null)}>
        <form className="space-y-3" onSubmit={submitReview}>
          <p className="rounded-lg bg-frost-100 px-3 py-2 text-sm text-ink-900">{review?.symptom.name}</p>
          <Field label={t("clinician.reviewNote")} htmlFor="rnote">
            <Textarea id="rnote" value={review?.note ?? ""} onChange={(event) => review && setReview({ ...review, note: event.target.value })} />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setReview(null)}>{t("common.cancel")}</Button>
            <Button type="submit">{t("clinician.review")}</Button>
          </div>
        </form>
      </Modal>

      <Modal open={panel === "followUp"} title={t("clinician.addFollowUp")} onClose={() => setPanel(null)}>
        <form className="space-y-3" onSubmit={submitFollowUp}>
          <Field label={t("clinician.followUps")} htmlFor="fsum">
            <Textarea id="fsum" required value={followUp.summary} onChange={(event) => setFollowUp({ ...followUp, summary: event.target.value })} />
          </Field>
          <Field label={t("tasks.due")} htmlFor="fdue">
            <Input id="fdue" type="datetime-local" value={followUp.due_at} onChange={(event) => setFollowUp({ ...followUp, due_at: event.target.value })} />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setPanel(null)}>{t("common.cancel")}</Button>
            <Button type="submit">{t("common.save")}</Button>
          </div>
        </form>
      </Modal>

      <Modal open={panel === "escalation"} title={t("clinician.escalation")} onClose={() => setPanel(null)}>
        <form className="space-y-3" onSubmit={submitEscalation}>
          <Field label={t("clinician.label")} htmlFor="elabel">
            <Input id="elabel" required value={escalation.label} onChange={(event) => setEscalation({ ...escalation, label: event.target.value })} />
          </Field>
          <Field label={t("clinician.reason")} htmlFor="ereason">
            <Textarea id="ereason" required value={escalation.reason} onChange={(event) => setEscalation({ ...escalation, reason: event.target.value })} />
          </Field>
          <Field label={t("clinician.action")} htmlFor="eaction">
            <Textarea id="eaction" value={escalation.action_taken} onChange={(event) => setEscalation({ ...escalation, action_taken: event.target.value })} />
          </Field>
          <p className="text-xs text-ink-500">{t("disclaimer.short")}</p>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setPanel(null)}>{t("common.cancel")}</Button>
            <Button type="submit">{t("common.save")}</Button>
          </div>
        </form>
      </Modal>

      <Modal open={panel === "instruction"} title={t("instructions.addInstruction")} onClose={() => setPanel(null)}>
        <form className="space-y-3" onSubmit={submitInstruction}>
          <Field label={t("instructions.instructionTitle")} htmlFor="ititle">
            <Input id="ititle" required value={instruction.title} onChange={(event) => setInstruction({ ...instruction, title: event.target.value })} />
          </Field>
          <Field label={t("instructions.bodyText")} htmlFor="ibody">
            <Textarea id="ibody" required className="min-h-[160px]" value={instruction.body_text} onChange={(event) => setInstruction({ ...instruction, body_text: event.target.value })} />
          </Field>
          <Field label={t("common.language")} htmlFor="ilang">
            <Input id="ilang" value={instruction.language} onChange={(event) => setInstruction({ ...instruction, language: event.target.value === "ar" ? "ar" : "en" })} placeholder="en / ar" />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setPanel(null)}>{t("common.cancel")}</Button>
            <Button type="submit">{t("common.save")}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
