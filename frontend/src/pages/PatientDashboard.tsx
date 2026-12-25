import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Dashboard } from "../api";
import { useI18n } from "../i18n";
import { Badge, Card, EmptyState, SectionTitle, Spinner } from "../components/ui";

function when(iso: string, lang: string) {
  return new Date(iso).toLocaleString(lang === "ar" ? "ar-EG" : "en-GB", {
    weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit",
  });
}

function daysUntil(iso: string) {
  return Math.ceil((new Date(iso).getTime() - Date.now()) / 86_400_000);
}

export function PatientDashboard() {
  const { t, lang, n, pct } = useI18n();
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);

  const weatherTried = useRef(false);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const payload = await api.get<Dashboard>("/patients/me/dashboard");
        if (cancelled) return;
        setData(payload);
        if (!weatherTried.current && (!payload.weather || payload.weather.status !== "ok")) {
          weatherTried.current = true;
          try {
            await api.post("/patients/me/weather/refresh");
            const refreshed = await api.get<Dashboard>("/patients/me/dashboard");
            if (!cancelled) setData(refreshed);
          } catch {
            /* no location saved, or provider down: the card shows its own notice */
          }
        }
      } catch {
        if (!cancelled) setError(t("errors.generic"));
      }
    })();
    return () => { cancelled = true; };
  }, [t]);

  const focus = useMemo(() => {
    if (!data) return null;
    const next = data.upcoming_appointments[0];
    const task = data.pending_tasks[0];
    if (next && daysUntil(next.starts_at) <= 2) {
      return { kind: "appointment" as const, title: lang === "ar" && next.title_ar ? next.title_ar : next.title, detail: when(next.starts_at, lang), meta: lang === "ar" && next.location_ar ? next.location_ar : next.location };
    }
    if (task) return { kind: "task" as const, title: task.title, detail: task.due_at ? when(task.due_at, lang) : "", meta: task.description };
    if (next) return { kind: "appointment" as const, title: lang === "ar" && next.title_ar ? next.title_ar : next.title, detail: when(next.starts_at, lang), meta: lang === "ar" && next.location_ar ? next.location_ar : next.location };
    return null;
  }, [data, lang]);

  if (error) return <EmptyState title={error} />;
  if (!data) return <Spinner label={t("common.loading")} />;

  const readiness = data.readiness;
  const pctValue = readiness.total ? readiness.completed / readiness.total : 0;
  const weather = data.weather;

  return (
    <div className="space-y-6">
      <section className="relative overflow-hidden rounded-3xl bg-ink-900 px-6 py-8 text-frost-100 sm:px-9 sm:py-10">
        <div className="absolute -right-20 -top-24 h-72 w-72 rounded-full border border-white/10" aria-hidden="true" />
        <div className="absolute -bottom-28 right-24 h-56 w-56 rounded-full border border-white/5" aria-hidden="true" />
        <p className="eyebrow text-frost-200/60">
          {new Date().toLocaleDateString(lang === "ar" ? "ar-EG" : "en-GB", { weekday: "long", day: "numeric", month: "long" })}
        </p>
        <h1 className="display mt-3 text-3xl font-semibold text-white sm:text-4xl">{t("dashboard.greeting", { name: lang === "ar" && data.greeting_name_ar ? data.greeting_name_ar : data.greeting_name })}</h1>
        <p className="mt-2 max-w-xl text-sm text-frost-200/75">{focus ? t("dashboard.todayNeeds") : t("dashboard.nothingToday")}</p>

        {focus ? (
          <div className="mt-6 rounded-2xl border border-white/10 bg-white/5 p-4 backdrop-blur sm:p-5">
            <div className="flex flex-wrap items-center gap-3">
              <Badge tone="warn">{focus.kind === "appointment" ? t("appointments.upcoming") : t("dashboard.tasks")}</Badge>
              <span className="text-sm font-semibold text-white">{focus.title}</span>
            </div>
            <p className="mt-2 text-sm text-frost-200/80 tnum">{focus.detail}{focus.meta ? ` · ${focus.meta}` : ""}</p>
          </div>
        ) : null}

        <div className="mt-6 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-frost-200/70">
          <span className="tnum">{t("dashboard.completedOf", { done: n(readiness.completed), total: n(readiness.total) })}</span>
          <span aria-hidden="true">·</span>
          <span className="tnum">{t("notifications.unread", { count: data.unread_notifications })}</span>
        </div>
      </section>

      <div className="grid gap-5 lg:grid-cols-[1.55fr_1fr]">
        <div className="space-y-5">
          <Card>
            <SectionTitle
              title={t("dashboard.upcoming")}
              action={<Link className="text-xs font-semibold text-brand-700 hover:underline" to="/appointments">{t("dashboard.viewAll")}</Link>}
            />
            {data.upcoming_appointments.length === 0 ? (
              <EmptyState title={t("dashboard.noUpcoming")} />
            ) : (
              <ol className="space-y-3">
                {data.upcoming_appointments.map((appointment) => {
                  const days = daysUntil(appointment.starts_at);
                  return (
                    <li key={appointment.id} className="flex items-start gap-4 rounded-xl border border-ink-200/70 p-3">
                      <div className="w-14 shrink-0 rounded-lg bg-brand-50 py-2 text-center">
                        <p className="text-[10px] font-semibold uppercase tracking-wide text-brand-700">
                          {new Date(appointment.starts_at).toLocaleDateString(lang === "ar" ? "ar-EG" : "en-GB", { month: "short" })}
                        </p>
                        <p className="display text-xl text-brand-900 tnum">{n(new Date(appointment.starts_at).getDate())}</p>
                      </div>
                      <div className="min-w-0">
                        <p className="truncate font-medium text-ink-900">{lang === "ar" && appointment.title_ar ? appointment.title_ar : appointment.title}</p>
                        <p className="mt-0.5 text-xs text-ink-500 tnum">{when(appointment.starts_at, lang)}{appointment.location ? ` · ${lang === "ar" && appointment.location_ar ? appointment.location_ar : appointment.location}` : ""}</p>
                      </div>
                      <span className="shrink-0 rounded-full bg-frost-100 px-2 py-0.5 text-[11px] font-medium text-ink-500 tnum">
                        {days <= 0 ? t("common.today") : days === 1 ? t("common.tomorrow") : t("common.inDays", { count: n(days) })}
                      </span>
                    </li>
                  );
                })}
              </ol>
            )}
          </Card>

          <Card>
            <SectionTitle
              title={t("dashboard.recentSymptoms")}
              action={<Link className="text-xs font-semibold text-brand-700 hover:underline" to="/symptoms">{t("dashboard.viewAll")}</Link>}
            />
            {data.recent_symptoms.length === 0 ? (
              <EmptyState title={t("dashboard.noSymptoms")} />
            ) : (
              <ul className="divide-y divide-ink-200/60">
                {data.recent_symptoms.slice(0, 4).map((entry) => (
                  <li key={entry.id} className="flex items-center gap-3 py-2.5">
                    <span className="w-40 truncate text-sm text-ink-800">{lang === "ar" && entry.name_ar ? entry.name_ar : entry.name}</span>
                    <span className="flex h-1.5 flex-1 overflow-hidden rounded-full bg-ink-100" aria-hidden="true">
                      <span className="bg-ember-500" style={{ width: `${entry.severity * 10}%` }} />
                    </span>
                    <span className="w-8 text-end text-xs font-semibold text-ink-600 tnum">{n(entry.severity)}</span>
                    <span className="hidden w-24 text-end text-xs text-ink-400 sm:block">
                      {new Date(entry.onset_at).toLocaleDateString(lang === "ar" ? "ar-EG" : "en-GB", { day: "numeric", month: "short" })}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>

        <div className="space-y-5">
          <Link to="/readiness" className="card block bg-gradient-to-b from-white to-frost-50 p-5 transition hover:shadow-lift">
            <p className="eyebrow">{t("dashboard.readiness")}</p>
            <div className="mt-3 flex items-end gap-3">
              <span className="display text-4xl text-ink-900 tnum" dir="ltr">{pct(pctValue)}</span>
              <span className="pb-1 text-xs text-ink-500 tnum">{t("dashboard.completedOf", { done: n(readiness.completed), total: n(readiness.total) })}</span>
            </div>
            <div className="mt-3 h-2 overflow-hidden rounded-full bg-ink-100">
              <div className="h-full rounded-full bg-brand-600" style={{ width: `${Math.round(pctValue * 100)}%` }} />
            </div>
          </Link>

          <Card>
            <p className="eyebrow">{t("dashboard.weather")}</p>
            {weather && weather.status === "ok" && weather.current ? (
              <>
                <p className="mt-2 display text-3xl text-ink-900 tnum">{n(Math.round(weather.current.temperature_c ?? 0))}°</p>
                <p className="text-sm text-ink-600">{lang === "ar" ? weather.current.condition_ar : weather.current.condition_en}</p>
                <p className="mt-1 text-xs text-ink-500 tnum">{lang === "ar" && weather.location_label_ar ? weather.location_label_ar : weather.location_label}</p>
                <p className="mt-2 text-[11px] text-ink-400">{weather.provider} · {weather.fetched_at ? when(weather.fetched_at, lang) : ""}</p>
              </>
            ) : (
              <p className="mt-2 text-sm text-ink-500">{weather?.notice ?? t("dashboard.addLocation")}</p>
            )}
          </Card>

          <Card>
            <SectionTitle title={t("dashboard.tasks")} />
            {data.pending_tasks.length === 0 ? (
              <p className="text-sm text-ink-500">{t("dashboard.noTasks")}</p>
            ) : (
              <ul className="space-y-2">
                {data.pending_tasks.slice(0, 3).map((task) => (
                  <li key={task.id} className="flex items-start gap-2 text-sm text-ink-700">
                    <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-ember-500" aria-hidden="true" />
                    <span className="min-w-0 truncate">{lang === "ar" && task.title_ar ? task.title_ar : task.title}</span>
                  </li>
                ))}
              </ul>
            )}
            <Link className="mt-3 inline-block text-xs font-semibold text-brand-700 hover:underline" to="/tasks">{t("tasks.title")}</Link>
          </Card>

          <Card>
            <SectionTitle title={t("dashboard.instructions")} />
            {data.instructions.length === 0 ? (
              <p className="text-sm text-ink-500">{t("dashboard.noInstructions")}</p>
            ) : (
              <ul className="space-y-2">
                {data.instructions.map((instruction) => (
                  <li key={instruction.id}>
                    <Link to="/instructions" className="block rounded-lg px-2 py-1.5 text-sm text-ink-700 hover:bg-frost-100">
                      {lang === "ar" && instruction.title_ar ? instruction.title_ar : instruction.title}
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
