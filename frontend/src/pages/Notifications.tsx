import { useEffect, useState } from "react";
import { api, type Notification } from "../api";
import { useI18n } from "../i18n";
import { Badge, Button, Card, EmptyState, Spinner, useToast } from "../components/ui";

const TONE: Record<string, "brand" | "warn" | "neutral" | "success" | "danger"> = {
  appointment_reminder: "brand",
  caregiver_task: "warn",
  care_instruction: "success",
  invitation: "brand",
  sync_failure: "danger",
  system: "neutral",
};

export function NotificationsPage() {
  const { t, lang } = useI18n();
  const toast = useToast();
  const [items, setItems] = useState<Notification[] | null>(null);

  useEffect(() => {
    api.get<Notification[]>("/notifications").then(setItems).catch(() => setItems([]));
  }, []);

  async function markAll() {
    await api.post("/notifications/read-all");
    setItems((current) => (current ?? []).map((item) => ({ ...item, read_at: item.read_at ?? new Date().toISOString() })));
    toast.push(t("notifications.markAll"), "success");
  }

  if (!items) return <Spinner label={t("common.loading")} />;

  return (
    <div className="space-y-5">
      <div className="flex items-end justify-between gap-3">
        <div>
          <h1 className="display text-2xl font-semibold text-ink-900">{t("notifications.title")}</h1>
          <p className="mt-1 text-sm text-ink-500">{t("notifications.unread", { count: items.filter((i) => !i.read_at).length })}</p>
        </div>
        <Button variant="secondary" onClick={markAll}>{t("notifications.markAll")}</Button>
      </div>
      {items.length === 0 ? (
        <EmptyState title={t("notifications.empty")} />
      ) : (
        <ul className="space-y-2">
          {items.map((item) => (
            <li key={item.id}>
              <Card className={item.read_at ? "opacity-70" : ""}>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={TONE[item.category] ?? "neutral"}>{t(`notifications.categories.${item.category}`) === `notifications.categories.${item.category}` ? item.category.replace(/_/g, " ") : t(`notifications.categories.${item.category}`)}</Badge>
                  <p className="text-sm font-medium text-ink-900">{item.title}</p>
                  <span className="ms-auto text-xs text-ink-400 tnum">
                    {new Date(item.created_at).toLocaleString(lang === "ar" ? "ar-EG" : "en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}
                  </span>
                </div>
                {item.body ? <p className="mt-1 text-sm text-ink-600">{item.body}</p> : null}
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
