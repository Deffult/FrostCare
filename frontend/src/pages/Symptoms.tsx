import { useCallback, useEffect, useState } from "react";
import { api, type Symptom } from "../api";
import { useI18n } from "../i18n";
import { Alert, Badge, Button, Card, EmptyState, Field, Input, Modal, QuietAction, Select, Spinner, Textarea, useToast } from "../components/ui";

interface Draft {
  client_uuid: string;
  name: string;
  severity: number;
  onset_at: string;
  pattern: "continuous" | "intermittent";
  notes: string | null;
}

const QUEUE_KEY = "frostcare.symptomQueue";

function readQueue(): Draft[] {
  try {
    return JSON.parse(localStorage.getItem(QUEUE_KEY) ?? "[]") as Draft[];
  } catch {
    return [];
  }
}

function writeQueue(items: Draft[]) {
  localStorage.setItem(QUEUE_KEY, JSON.stringify(items));
}

export function SymptomsPage() {
  const { t, lang } = useI18n();
  const toast = useToast();
  const [items, setItems] = useState<Symptom[] | null>(null);
  const [queue, setQueue] = useState<Draft[]>(readQueue);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    name: "",
    severity: 4,
    onset_at: new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16),
    pattern: "intermittent" as "continuous" | "intermittent",
    notes: "",
  });

  const load = useCallback(() => {
    api.get<Symptom[]>("/patients/me/symptoms").then(setItems).catch(() => setError(t("errors.generic")));
  }, [t]);

  const flush = useCallback(async () => {
    const pending = readQueue();
    if (pending.length === 0) return;
    try {
      const result = await api.post<{ results: { client_uuid: string; status: string }[] }>("/sync/symptoms", pending);
      const settled = new Set(result.results.filter((r) => r.status !== "failed").map((r) => r.client_uuid));
      const remaining = pending.filter((item) => !settled.has(item.client_uuid));
      writeQueue(remaining);
      setQueue(remaining);
      load();
    } catch {
      /* still offline; the queue stays on the device */
    }
  }, [load]);

  useEffect(() => {
    load();
    void flush();
    const handler = () => void flush();
    window.addEventListener("online", handler);
    return () => window.removeEventListener("online", handler);
  }, [load, flush]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!form.name.trim()) return;
    setBusy(true);
    setError(null);
    const draft: Draft = {
      client_uuid: crypto.randomUUID(),
      name: form.name.trim(),
      severity: form.severity,
      onset_at: new Date(form.onset_at).toISOString(),
      pattern: form.pattern,
      notes: form.notes.trim() || null,
    };
    try {
      await api.post("/patients/me/symptoms", draft);
      toast.push(t("symptoms.saved"), "success");
      setOpen(false);
      setForm({ ...form, name: "", notes: "" });
      load();
    } catch {
      const next = [...readQueue(), draft];
      writeQueue(next);
      setQueue(next);
      toast.push(t("symptoms.savedOffline"), "info");
      setOpen(false);
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    await api.del(`/patients/me/symptoms/${id}`);
    toast.push(t("common.delete"), "success");
    load();
  }

  if (error && !items) return <EmptyState title={error} />;
  if (!items) return <Spinner label={t("common.loading")} />;

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="display text-2xl font-semibold text-ink-900">{t("symptoms.title")}</h1>
          <p className="mt-1 text-sm text-ink-500">{t("symptoms.subtitle")}</p>
        </div>
        <Button onClick={() => setOpen(true)}>{t("symptoms.add")}</Button>
      </header>

      {queue.length > 0 ? (
        <Alert tone="warn" title={t("symptoms.syncPending", { count: queue.length })}>
          <div className="flex items-center justify-between gap-3">
            <span>{t("symptoms.offlineNotice")}</span>
            <Button variant="secondary" onClick={() => void flush()}>{t("symptoms.syncNow")}</Button>
          </div>
        </Alert>
      ) : null}

      <p className="text-xs text-ink-500">{t("symptoms.notDiagnosis")}</p>

      {items.length === 0 ? (
        <EmptyState title={t("symptoms.empty")} action={<Button onClick={() => setOpen(true)}>{t("symptoms.add")}</Button>} />
      ) : (
        <Card className="overflow-hidden p-0">
          <table className="w-full text-sm">
            <caption className="sr-only">{t("symptoms.history")}</caption>
            <thead className="bg-frost-100/70 text-start text-xs uppercase tracking-wide text-ink-500">
              <tr>
                <th scope="col" className="px-4 py-2 text-start font-semibold">{t("symptoms.name")}</th>
                <th scope="col" className="px-4 py-2 text-start font-semibold">{t("symptoms.severity")}</th>
                <th scope="col" className="px-4 py-2 text-start font-semibold">{t("symptoms.onset")}</th>
                <th scope="col" className="px-4 py-2 text-start font-semibold">{t("symptoms.pattern")}</th>
                <th scope="col" className="px-4 py-2"><span className="sr-only">{t("common.edit")}</span></th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-200/60">
              {items.map((entry) => (
                <tr key={entry.id} className="group">
                  <td className="px-4 py-3">
                    <p className="font-medium text-ink-900">{lang === "ar" && entry.name_ar ? entry.name_ar : entry.name}</p>
                    {entry.notes ? <p className="mt-0.5 line-clamp-2 text-xs text-ink-500">{entry.notes}</p> : null}
                    {entry.clinician_reviewed_at ? <Badge tone="success">{t("symptoms.reviewed")}</Badge> : null}
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex items-center gap-2">
                      <span className="flex h-1.5 w-20 overflow-hidden rounded-full bg-ink-100" aria-hidden="true">
                        <span className="bg-ember-500" style={{ width: `${entry.severity * 10}%` }} />
                      </span>
                      <span className="text-xs font-semibold text-ink-600 tnum">{entry.severity}</span>
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-ink-600 tnum">
                    {new Date(entry.onset_at).toLocaleString(lang === "ar" ? "ar-EG" : "en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}
                  </td>
                  <td className="px-4 py-3 text-xs text-ink-600">{t(`symptoms.${entry.pattern}`)}</td>
                  <td className="px-4 py-3 text-end">
                    <QuietAction
                      itemName={entry.name}
                      actionLabel={t("common.delete")}
                      confirmTitle={t("symptoms.deleteTitle")}
                      confirmBody={t("symptoms.deleteBody")}
                      confirmLabel={t("common.delete")}
                      onConfirm={() => remove(entry.id)}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <Modal open={open} title={t("symptoms.add")} onClose={() => setOpen(false)}>
        <form className="space-y-4" onSubmit={submit}>
          <Field label={t("symptoms.name")} htmlFor="sname">
            <Input id="sname" required value={form.name} placeholder={t("symptoms.namePlaceholder")} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </Field>
          <Field label={`${t("symptoms.severity")}: ${form.severity} / 10`} htmlFor="sseverity">
            <input
              id="sseverity"
              type="range"
              min={0}
              max={10}
              step={1}
              value={form.severity}
              onChange={(e) => setForm({ ...form, severity: Number(e.target.value) })}
              className="w-full accent-brand-700"
              aria-valuemin={0}
              aria-valuemax={10}
              aria-valuenow={form.severity}
            />
          </Field>
          <Field label={t("symptoms.onset")} htmlFor="sonset">
            <Input id="sonset" type="datetime-local" required value={form.onset_at} onChange={(e) => setForm({ ...form, onset_at: e.target.value })} />
          </Field>
          <Field label={t("symptoms.pattern")} htmlFor="spattern">
            <Select id="spattern" value={form.pattern} onChange={(e) => setForm({ ...form, pattern: e.target.value as "continuous" | "intermittent" })}>
              <option value="continuous">{t("symptoms.continuous")}</option>
              <option value="intermittent">{t("symptoms.intermittent")}</option>
            </Select>
          </Field>
          <Field label={`${t("symptoms.notes")} (${t("common.optional")})`} htmlFor="snotes">
            <Textarea id="snotes" value={form.notes} placeholder={t("symptoms.notesPlaceholder")} onChange={(e) => setForm({ ...form, notes: e.target.value })} />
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
