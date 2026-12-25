import { useCallback, useEffect, useState } from "react";
import { api, type Appointment } from "../api";
import { useI18n } from "../i18n";
import { Badge, Button, Card, EmptyState, Field, Input, Modal, QuietAction, SectionTitle, Select, Spinner, Textarea, useToast } from "../components/ui";

export function AppointmentsPage() {
  const { t, lang, n } = useI18n();
  const toast = useToast();
  const [items, setItems] = useState<Appointment[] | null>(null);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [form, setForm] = useState({
    title: "",
    appointment_type: "treatment",
    location: "",
    starts_at: new Date(Date.now() + 86_400_000 - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16),
    notes: "",
    reminder_minutes_before: 1440,
  });

  const load = useCallback(() => {
    api.get<Appointment[]>("/patients/me/appointments").then(setItems).catch(() => setItems([]));
  }, []);

  useEffect(() => { load(); }, [load]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    try {
      await api.post("/patients/me/appointments", {
        ...form,
        starts_at: new Date(form.starts_at).toISOString(),
        location: form.location || null,
        notes: form.notes || null,
      });
      toast.push(t("appointments.created"), "success");
      setOpen(false);
      setForm({ ...form, title: "", location: "", notes: "" });
      load();
    } finally {
      setBusy(false);
    }
  }

  async function cancel(appointment: Appointment) {
    await api.post(`/patients/me/appointments/${appointment.id}/cancel`, { reason: null });
    toast.push(t("appointments.cancelled"), "info");
    load();
  }

  async function toggleChecklist(appointment: Appointment, key: string) {
    const checklist = appointment.preparation_checklist.map((item) =>
      item.key === key ? { ...item, done: !item.done } : item,
    );
    await api.patch(`/patients/me/appointments/${appointment.id}`, { preparation_checklist: checklist });
    load();
  }

  if (!items) return <Spinner label={t("common.loading")} />;

  const now = Date.now();
  const upcoming = items.filter((a) => a.status === "scheduled" && new Date(a.starts_at).getTime() >= now);
  const past = items.filter((a) => !upcoming.includes(a));

  const renderCard = (appointment: Appointment) => {
    const title = lang === "ar" && appointment.title_ar ? appointment.title_ar : appointment.title;
    const location = lang === "ar" && appointment.location_ar ? appointment.location_ar : appointment.location;
    return (
      <Card key={appointment.id} className="group">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-semibold text-ink-900">{title}</h3>
              <Badge tone={appointment.status === "cancelled" ? "danger" : appointment.status === "completed" ? "neutral" : "brand"}>
                {t(`appointments.${appointment.status}`)}
              </Badge>
            </div>
            <p className="mt-1 text-sm text-ink-600 tnum">
              {new Date(appointment.starts_at).toLocaleString(lang === "ar" ? "ar-EG" : "en-GB", {
                weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
              })}
              {location ? ` · ${location}` : ""}
            </p>
            {appointment.notes ? <p className="mt-1 text-sm text-ink-500">{appointment.notes}</p> : null}
          </div>
          {appointment.status === "scheduled" ? (
            <QuietAction
              itemName={title}
              actionLabel={t("appointments.cancelAppointment")}
              confirmTitle={t("appointments.cancelConfirm")}
              confirmBody={t("appointments.cancelBody")}
              confirmLabel={t("appointments.cancelAppointment")}
              onConfirm={() => cancel(appointment)}
            />
          ) : null}
        </div>
        {appointment.preparation_checklist.length > 0 ? (
          <div className="mt-3 rounded-xl bg-frost-100/70 p-3">
            <p className="eyebrow">{t("appointments.preparation")}</p>
            <ul className="mt-2 space-y-1.5">
              {appointment.preparation_checklist.map((item) => (
                <li key={item.key}>
                  <label className="flex items-center gap-2 text-sm text-ink-700">
                    <input type="checkbox" checked={item.done} onChange={() => void toggleChecklist(appointment, item.key)} className="h-4 w-4 rounded border-ink-300 accent-brand-700" />
                    <span className={item.done ? "text-ink-400 line-through" : ""}>{item.label}</span>
                  </label>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </Card>
    );
  };

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="display text-2xl font-semibold text-ink-900">{t("appointments.title")}</h1>
          <p className="mt-1 text-sm text-ink-500">{t("appointments.subtitle")}</p>
        </div>
        <Button onClick={() => setOpen(true)}>{t("appointments.add")}</Button>
      </header>

      <section className="space-y-3">
        <SectionTitle title={t("appointments.upcoming")} />
        {upcoming.length === 0 ? <EmptyState title={t("appointments.empty")} /> : upcoming.map(renderCard)}
      </section>

      {past.length > 0 ? (
        <section className="space-y-3">
          <SectionTitle title={t("appointments.history")} />
          {past.map(renderCard)}
        </section>
      ) : null}

      <Modal open={open} title={t("appointments.add")} onClose={() => setOpen(false)}>
        <form className="space-y-4" onSubmit={submit}>
          <Field label={t("appointments.apptTitle")} htmlFor="atitle">
            <Input id="atitle" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label={t("appointments.type")} htmlFor="atype">
              <Select id="atype" value={form.appointment_type} onChange={(e) => setForm({ ...form, appointment_type: e.target.value })}>
                <option value="treatment">{t("appointments.treatment")}</option>
                <option value="test">{t("appointments.test")}</option>
                <option value="review">{t("appointments.review")}</option>
                <option value="other">{t("appointments.other")}</option>
              </Select>
            </Field>
            <Field label={t("appointments.location")} htmlFor="aloc">
              <Input id="aloc" value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} />
            </Field>
          </div>
          <Field label={t("appointments.starts")} htmlFor="astart">
            <Input id="astart" type="datetime-local" required value={form.starts_at} onChange={(e) => setForm({ ...form, starts_at: e.target.value })} />
          </Field>
          <Field label={t("appointments.reminder")} hint={t("appointments.reminderHelp")} htmlFor="arem">
            <Select id="arem" value={form.reminder_minutes_before} onChange={(e) => setForm({ ...form, reminder_minutes_before: Number(e.target.value) })}>
              <option value={60}>{`${n(1)} ${t("common.hours")}`}</option>
              <option value={1440}>{`${n(24)} ${t("common.hours")}`}</option>
              <option value={2880}>{`${n(48)} ${t("common.hours")}`}</option>
            </Select>
          </Field>
          <Field label={`${t("appointments.notes")} (${t("common.optional")})`} htmlFor="anotes">
            <Textarea id="anotes" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>{t("common.cancel")}</Button>
            <Button type="submit" disabled={busy}>{busy ? t("common.loading") : t("common.save")}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
