import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError, type PatientSummary } from "../api";
import { useI18n } from "../i18n";
import { Alert, Badge, Button, Card, EmptyState, Field, Input, Modal, Spinner, useToast } from "../components/ui";

export function ClinicianPortal() {
  const { t, lang, n } = useI18n();
  const toast = useToast();
  const [patients, setPatients] = useState<PatientSummary[] | null>(null);
  const [open, setOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api.get<PatientSummary[]>("/clinician/patients").then(setPatients).catch(() => setPatients([]));
  }, []);

  useEffect(() => { load(); }, [load]);

  async function assign(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await api.post("/clinician/assignments", { patient_email: email.trim() });
      toast.push(t("clinician.assign"), "success");
      setOpen(false);
      setEmail("");
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("errors.generic"));
    }
  }

  if (!patients) return <Spinner label={t("common.loading")} />;

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="display text-2xl font-semibold text-ink-900">{t("clinician.title")}</h1>
          <p className="mt-1 text-sm text-ink-500">{t("clinician.subtitle")}</p>
        </div>
        <Button onClick={() => setOpen(true)}>{t("clinician.assign")}</Button>
      </header>

      {patients.length === 0 ? <EmptyState title={t("clinician.empty")} /> : null}

      <div className="grid gap-3">
        {patients.map((patient) => (
          <Card key={patient.patient_user_id} className="transition hover:shadow-lift">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="min-w-0">
                <Link to={`/clinician/${patient.patient_user_id}`} className="text-base font-semibold text-ink-900 hover:text-brand-800">
                  {patient.full_name}
                </Link>
                <p className="mt-0.5 text-xs text-ink-500">
                  {patient.treatment_context ?? "—"}{patient.city ? ` · ${patient.city}` : ""}
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <Badge tone="brand">{t("appointments.upcoming")}: {n(patient.upcoming_appointments)}</Badge>
                <Badge tone={patient.symptoms_last_7_days > 0 ? "warn" : "neutral"}>
                  {t("clinician.symptoms")} ({n(7)}d): {n(patient.symptoms_last_7_days)}
                </Badge>
                {patient.last_symptom_at ? (
                  <span className="text-ink-500 tnum">{t("clinician.lastEntry")}: 
                    {new Date(patient.last_symptom_at).toLocaleDateString(lang === "ar" ? "ar-EG" : "en-GB", { day: "numeric", month: "short" })}
                  </span>
                ) : null}
                <Link className="font-semibold text-brand-700 hover:underline" to={`/clinician/${patient.patient_user_id}`}>
                  {t("clinician.openRecord")}
                </Link>
              </div>
            </div>
          </Card>
        ))}
      </div>

      <Modal open={open} title={t("clinician.assign")} onClose={() => setOpen(false)}>
        <form className="space-y-4" onSubmit={assign}>
          {error ? <Alert tone="danger">{error}</Alert> : null}
          <Field label={t("clinician.assignEmail")} htmlFor="pemail">
            <Input id="pemail" type="email" required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="patient@demo.frostcare.app" />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>{t("common.cancel")}</Button>
            <Button type="submit">{t("clinician.assign")}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
