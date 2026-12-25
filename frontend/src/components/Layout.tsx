import { useEffect, useState, type ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { api, type Notification } from "../api";
import { Badge } from "./ui";

interface NavItem { to: string; key: string; }

const NAV: Record<string, NavItem[]> = {
  patient: [
    { to: "/", key: "nav.dashboard" },
    { to: "/symptoms", key: "nav.symptoms" },
    { to: "/appointments", key: "nav.appointments" },
    { to: "/readiness", key: "nav.readiness" },
    { to: "/instructions", key: "nav.instructions" },
    { to: "/tasks", key: "nav.tasks" },
    { to: "/care", key: "nav.careCircle" },
    { to: "/settings", key: "nav.settings" },
  ],
  caregiver: [
    { to: "/caregiver", key: "care.patients" },
    { to: "/notifications", key: "nav.notifications" },
    { to: "/settings", key: "nav.settings" },
  ],
  clinician: [
    { to: "/clinician", key: "clinician.title" },
    { to: "/notifications", key: "nav.notifications" },
    { to: "/settings", key: "nav.settings" },
  ],
};

function Mark() {
  return (
    <svg viewBox="0 0 32 32" className="h-8 w-8" aria-hidden="true">
      <circle cx="16" cy="16" r="15" fill="#153c4c" />
      <g stroke="#dcebf2" strokeWidth="1.6" strokeLinecap="round">
        <path d="M16 6v20M6.6 11l18.8 10M25.4 11L6.6 21" />
      </g>
      <circle cx="16" cy="16" r="2.6" fill="#d97e2b" />
    </svg>
  );
}

export function Layout({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const { t, lang, setLang, dir, n } = useI18n();
  const navigate = useNavigate();
  const [unread, setUnread] = useState(0);
  const [offline, setOffline] = useState(typeof navigator !== "undefined" ? !navigator.onLine : false);

  useEffect(() => {
    const goOnline = () => setOffline(false);
    const goOffline = () => setOffline(true);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, []);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    api.get<Notification[]>("/notifications")
      .then((items) => { if (!cancelled) setUnread(items.filter((item) => !item.read_at).length); })
      .catch(() => undefined);
    return () => { cancelled = true; };
  }, [user]);

  if (!user) return <>{children}</>;
  const items = NAV[user.role] ?? NAV.patient;

  return (
    <div className="min-h-screen bg-frost-50">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-white focus:px-3 focus:py-2">
        Skip to content
      </a>
      {offline ? (
        <div className="bg-ink-900 px-4 py-1.5 text-center text-xs font-medium text-frost-100" role="status">
          {t("common.offline")} — {t("symptoms.offlineNotice")}
        </div>
      ) : null}

      <header className="sticky top-0 z-30 border-b border-ink-200/70 bg-frost-50/85 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center gap-3 px-4 py-3">
          <NavLink to="/" className="flex items-center gap-2.5" aria-label={t("appName")}>
            <Mark />
            <span className="display text-lg font-semibold tracking-tight text-ink-900">FrostCare</span>
          </NavLink>
          <span className="hidden rounded-full border border-ink-200 bg-white px-2.5 py-0.5 text-[11px] font-medium text-ink-500 sm:inline">
            {t(`roles.${user.role}`)}
          </span>
          <div className="ms-auto flex items-center gap-1.5">
            <button
              type="button"
              onClick={() => setLang(lang === "en" ? "ar" : "en")}
              className="rounded-lg border border-ink-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-ink-700 hover:bg-frost-100"
              aria-label={lang === "en" ? "Switch to Arabic" : "التبديل إلى الإنجليزية"}
            >
              {lang === "en" ? "العربية" : "English"}
            </button>
            <NavLink to="/notifications" className="inline-flex items-center gap-1.5 rounded-lg border border-ink-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-ink-700 hover:bg-frost-100">
              <span>{t("nav.notifications")}</span>
              {unread > 0 ? (
                <span className="inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-ember-600 px-1 text-[10px] font-bold text-white tnum">
                  {n(unread)}
                </span>
              ) : null}
            </NavLink>            <button
              type="button"
              onClick={async () => { await logout(); navigate("/login"); }}
              className="rounded-lg px-2.5 py-1.5 text-xs font-semibold text-ink-500 hover:bg-frost-100"
            >
              {t("common.signOut")}
            </button>
          </div>
        </div>
      </header>

      <div className="mx-auto flex max-w-6xl gap-8 px-4 py-6">
        <nav aria-label="Main" className="hidden w-52 shrink-0 lg:block">
          <ul className="sticky top-20 space-y-1">
            {items.map((item) => (
              <li key={item.to}>
                <NavLink
                  to={item.to}
                  end={item.to === "/"}
                  className={({ isActive }) =>
                    `block rounded-xl px-3 py-2 text-sm transition ${
                      isActive ? "bg-white font-semibold text-brand-900 shadow-card ring-1 ring-ink-300" : "text-ink-600 hover:bg-white/70"
                    }`
                  }
                >
                  {t(item.key)}
                </NavLink>
              </li>
            ))}
          </ul>
        </nav>

        <main id="main" className="min-w-0 flex-1 pb-24 lg:pb-6" dir={dir}>
          {children}
        </main>
      </div>

      <nav aria-label="Main" className="fixed inset-x-0 bottom-0 z-30 border-t border-ink-200 bg-white/95 px-2 py-1.5 backdrop-blur lg:hidden">
        <ul className="flex items-center justify-between gap-1 overflow-x-auto">
          {items.slice(0, 5).map((item) => (
            <li key={item.to} className="flex-1">
              <NavLink
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  `block truncate rounded-lg px-2 py-2 text-center text-[11px] font-medium ${
                    isActive ? "bg-brand-50 text-brand-800" : "text-ink-500"
                  }`
                }
              >
                {t(item.key)}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <footer className="mx-auto max-w-6xl px-4 pb-8 pt-2 text-xs text-ink-500">
        <p>{t("disclaimer.short")} {t("disclaimer.emergency")}</p>
        <p className="mt-1 flex items-center gap-2">
          <Badge tone="neutral">FrostCare 1.0</Badge>
          <span>AI for People · 12 Days of AI</span>
        </p>
      </footer>
    </div>
  );
}
