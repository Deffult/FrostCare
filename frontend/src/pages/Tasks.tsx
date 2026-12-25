import { useCallback, useEffect, useState } from "react";
import { api, type Task } from "../api";
import { useI18n } from "../i18n";
import { Badge, Button, Card, EmptyState, Field, Input, Modal, Spinner, Textarea, useToast } from "../components/ui";

export function TasksPage() {
  const { t, lang } = useI18n();
  const toast = useToast();
  const [items, setItems] = useState<Task[] | null>(null);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ title: "", description: "", due_at: "" });

  const load = useCallback(() => {
    api.get<Task[]>("/patients/me/tasks").then(setItems).catch(() => setItems([]));
  }, []);

  useEffect(() => { load(); }, [load]);

  async function create(event: React.FormEvent) {
    event.preventDefault();
    await api.post("/patients/me/tasks", {
      title: form.title,
      description: form.description || null,
      due_at: form.due_at ? new Date(form.due_at).toISOString() : null,
    });
    toast.push(t("tasks.created"), "success");
    setOpen(false);
    setForm({ title: "", description: "", due_at: "" });
    load();
  }

  async function toggle(task: Task) {
    await api.patch(`/patients/me/tasks/${task.id}`, { status: task.status === "done" ? "pending" : "done" });
    load();
  }

  if (!items) return <Spinner label={t("common.loading")} />;
  const pending = items.filter((task) => task.status === "pending");
  const done = items.filter((task) => task.status !== "pending");

  const row = (task: Task) => (
    <li key={task.id} className="flex items-start gap-3 py-3">
      <input
        type="checkbox"
        checked={task.status === "done"}
        onChange={() => void toggle(task)}
        className="mt-1 h-4 w-4 rounded border-ink-300 accent-brand-700"
        aria-label={`${t("tasks.markDone")}: ${task.title}`}
      />
      <div className="min-w-0">
        <p className={`text-sm ${task.status === "done" ? "text-ink-400 line-through" : "font-medium text-ink-900"}`}>{lang === "ar" && task.title_ar ? task.title_ar : task.title}</p>
        {task.description ? <p className="mt-0.5 text-xs text-ink-500">{task.description}</p> : null}
        {task.due_at ? (
          <p className="mt-0.5 text-xs text-ink-400 tnum">
            {t("tasks.due")}: {new Date(task.due_at).toLocaleDateString(lang === "ar" ? "ar-EG" : "en-GB", { day: "numeric", month: "short" })}
          </p>
        ) : null}
      </div>
      {task.assigned_to_user_id ? <Badge tone="brand">{t("tasks.shared")}</Badge> : null}
    </li>
  );

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="display text-2xl font-semibold text-ink-900">{t("tasks.title")}</h1>
          <p className="mt-1 text-sm text-ink-500">{t("tasks.subtitle")}</p>
        </div>
        <Button onClick={() => setOpen(true)}>{t("tasks.add")}</Button>
      </header>

      {items.length === 0 ? <EmptyState title={t("tasks.empty")} /> : null}

      {pending.length > 0 ? (
        <Card>
          <p className="eyebrow">{t("dashboard.tasks")}</p>
          <ul className="mt-2 divide-y divide-ink-200/60">{pending.map(row)}</ul>
        </Card>
      ) : null}

      {done.length > 0 ? (
        <Card>
          <p className="eyebrow">{t("tasks.completed")}</p>
          <ul className="mt-2 divide-y divide-ink-200/60">{done.map(row)}</ul>
        </Card>
      ) : null}

      <Modal open={open} title={t("tasks.add")} onClose={() => setOpen(false)}>
        <form className="space-y-4" onSubmit={create}>
          <Field label={t("tasks.taskTitle")} htmlFor="ttitle">
            <Input id="ttitle" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </Field>
          <Field label={`${t("tasks.description")} (${t("common.optional")})`} htmlFor="tdesc">
            <Textarea id="tdesc" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </Field>
          <Field label={`${t("tasks.due")} (${t("common.optional")})`} htmlFor="tdue">
            <Input id="tdue" type="date" value={form.due_at} onChange={(e) => setForm({ ...form, due_at: e.target.value })} />
          </Field>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>{t("common.cancel")}</Button>
            <Button type="submit">{t("common.save")}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
