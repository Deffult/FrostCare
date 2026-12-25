import { useCallback, useEffect, useState } from "react";
import { api, type Readiness } from "../api";
import { useI18n } from "../i18n";
import { Card, Spinner, useToast } from "../components/ui";

export function ReadinessPage() {
  const { t, lang } = useI18n();
  const toast = useToast();
  const [plan, setPlan] = useState<Readiness | null>(null);

  const load = useCallback(() => {
    api.get<Readiness>("/patients/me/readiness").then(setPlan).catch(() => undefined);
  }, []);

  useEffect(() => { load(); }, [load]);

  async function save(items: Readiness["items"]) {
    try {
      const updated = await api.put<Readiness>("/patients/me/readiness", {
        items: items.map((item) => ({ key: item.key, label: lang === "ar" ? item.label_ar : item.label_en, done: item.done })),
      });
      setPlan(updated);
      toast.push(t("readiness.saved"), "success");
    } catch {
      toast.push(t("errors.generic"), "danger");
    }
  }

  if (!plan) return <Spinner label={t("common.loading")} />;

  const ratio = plan.total ? plan.completed / plan.total : 0;
  const percentLabel = new Intl.NumberFormat(lang === "ar" ? "ar-EG" : "en-GB", {
    style: "percent",
    maximumFractionDigits: 0,
  }).format(ratio);

  return (
    <div className="space-y-5">
      <header>
        <h1 className="display text-2xl font-semibold text-ink-900">{t("readiness.title")}</h1>
        <p className="mt-1 text-sm text-ink-500">{t("readiness.subtitle")}</p>
      </header>

      <Card className="bg-gradient-to-b from-white to-frost-50">
        <div className="flex items-end gap-3">
          <span className="display text-4xl text-ink-900 tnum" dir="ltr">{percentLabel}</span>
          <span className="pb-1 text-sm text-ink-500 tnum">{t("readiness.progress", { done: plan.completed, total: plan.total })}</span>
          <span className="pb-1.5 text-[11px] text-ink-400">{t("readiness.autosave")}</span>
        </div>
        <div className="mt-3 h-2 overflow-hidden rounded-full bg-ink-100">
          <div className="h-full rounded-full bg-brand-600 transition-all" style={{ width: `${Math.round(ratio * 100)}%` }} />
        </div>
      </Card>

      <Card>
        <p className="text-sm text-ink-500">{t("readiness.intro")}</p>
        <ul className="mt-4 divide-y divide-ink-200/60">
          {plan.items.map((item) => (
            <li key={item.key} className="py-2">
              <label className="flex items-center gap-3 text-sm">
                <input
                  type="checkbox"
                  checked={item.done}
                  onChange={() => {
                    const next = plan.items.map((entry) => (entry.key === item.key ? { ...entry, done: !entry.done } : entry));
                    setPlan({ ...plan, items: next, completed: next.filter((entry) => entry.done).length });
                    void save(next);
                  }}
                  className="h-4 w-4 rounded border-ink-300 accent-brand-700"
                />
                <span className={item.done ? "text-ink-400 line-through" : "text-ink-800"}>
                  {lang === "ar" ? item.label_ar : item.label_en}
                </span>
              </label>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
