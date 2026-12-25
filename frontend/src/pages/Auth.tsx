import { useState, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { ApiError, type Role } from "../api";
import { Alert, Button, Field, Input, Select } from "../components/ui";

function Mark() {
  return (
    <svg viewBox="0 0 32 32" className="h-9 w-9" aria-hidden="true">
      <circle cx="16" cy="16" r="15" fill="#1d6a86" />
      <g stroke="#dcebf2" strokeWidth="1.6" strokeLinecap="round">
        <path d="M16 6v20M6.6 11l18.8 10M25.4 11L6.6 21" />
      </g>
      <circle cx="16" cy="16" r="2.6" fill="#d97e2b" />
    </svg>
  );
}

function AuthShell({ children, aside }: { children: ReactNode; aside: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.05fr_1fr]">
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-ink-900 p-10 text-frost-100 lg:flex">
        <div className="absolute -right-24 -top-24 h-96 w-96 rounded-full border border-white/10" aria-hidden="true" />
        <div className="absolute -bottom-32 -left-16 h-80 w-80 rounded-full border border-white/10" aria-hidden="true" />
        <div className="relative">
          <div className="flex items-center gap-3">
            <Mark />
            <span className="display text-xl font-semibold">FrostCare</span>
          </div>
          {aside}
        </div>
        <p className="relative max-w-sm text-xs leading-relaxed text-frost-200/70">
          FrostCare supports coordination and understanding. It does not diagnose, prescribe, or replace a care team.
        </p>
      </aside>
      <main className="flex items-center justify-center px-5 py-10">
        <div className="w-full max-w-md">{children}</div>
      </main>
    </div>
  );
}

export function LoginPage() {
  const { login } = useAuth();
  const { t } = useI18n();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password);
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell
      aside={
        <div className="mt-16">
          <p className="eyebrow text-frost-200/60">Winter-aware oncology support</p>
          <h1 className="display mt-4 max-w-md text-4xl font-semibold leading-tight text-white">
            A calmer way to carry a treatment week.
          </h1>
          <p className="mt-5 max-w-sm text-sm leading-relaxed text-frost-200/80">
            Treatment days, symptoms, preparation and your care team's instructions, in one place you can read at 6am in February.
          </p>
        </div>
      }
    >
      <h1 className="display text-3xl font-semibold text-ink-900">{t("auth.loginTitle")}</h1>
      <p className="mt-2 text-sm text-ink-500">{t("auth.loginSubtitle")}</p>
      <form className="mt-7 space-y-4" onSubmit={submit} noValidate>
        {error ? <Alert tone="danger">{error}</Alert> : null}
        <Field label={t("common.email")} htmlFor="email">
          <Input id="email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label={t("common.password")} htmlFor="password">
          <Input id="password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Button type="submit" disabled={busy} className="w-full">
          {busy ? t("common.loading") : t("auth.signIn")}
        </Button>
      </form>
      <p className="mt-5 text-sm text-ink-500">
        {t("auth.noAccount")}{" "}
        <Link className="font-semibold text-brand-700 underline-offset-4 hover:underline" to="/register">
          {t("auth.signUp")}
        </Link>
      </p>
      <div className="mt-8 rounded-xl border border-ink-200 bg-white/70 p-4 text-xs text-ink-600">
        <p className="font-semibold text-ink-800">{t("auth.demoAccounts")}</p>
        <p className="mt-1 text-ink-500">{t("auth.demoHint")}</p>
        <ul className="mt-2 space-y-1 font-mono text-[11px]">
          <li>patient@demo.frostcare.app · FrostCare-Demo-2027</li>
          <li>caregiver@demo.frostcare.app · FrostCare-Demo-2027</li>
          <li>clinician@demo.frostcare.app · FrostCare-Demo-2027</li>
        </ul>
      </div>
    </AuthShell>
  );
}

const ROLE_OPTIONS: { value: Role; hint: string }[] = [
  { value: "patient", hint: "Record symptoms, plan treatment days, read instructions." },
  { value: "caregiver", hint: "See only what a patient chooses to share." },
  { value: "clinician", hint: "Review assigned patients and write instructions." },
];

export function RegisterPage() {
  const { register } = useAuth();
  const { t, lang } = useI18n();
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: "", email: "", password: "", role: "patient" as Role });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await register({ ...form, email: form.email.trim(), preferred_language: lang });
      navigate("/");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell
      aside={
        <div className="mt-16">
          <h1 className="display max-w-md text-4xl font-semibold leading-tight text-white">One account. Three ways to use it.</h1>
          <p className="mt-5 max-w-sm text-sm leading-relaxed text-frost-200/80">
            A patient keeps the plan. A caregiver shares the load. A clinician keeps the instructions straight. Consent decides what crosses between them.
          </p>
        </div>
      }
    >
      <h1 className="display text-3xl font-semibold text-ink-900">{t("auth.registerTitle")}</h1>
      <p className="mt-2 text-sm text-ink-500">{t("auth.registerSubtitle")}</p>
      <form className="mt-6 space-y-4" onSubmit={submit} noValidate>
        {error ? <Alert tone="danger">{error}</Alert> : null}
        <Field label={t("common.fullName")} htmlFor="name">
          <Input id="name" required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} autoComplete="name" />
        </Field>
        <Field label={t("common.email")} htmlFor="remail">
          <Input id="remail" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} autoComplete="email" />
        </Field>
        <Field label={t("common.password")} hint={t("auth.passwordHint")} htmlFor="rpassword">
          <Input id="rpassword" type="password" required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} autoComplete="new-password" />
        </Field>
        <Field label={t("common.fullName") + " · " + t("roles.patient")} htmlFor="role">
          <Select id="role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}>
            {ROLE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>{t(`roles.${option.value}`)}</option>
            ))}
          </Select>
        </Field>
        <p className="text-xs text-ink-500">{ROLE_OPTIONS.find((o) => o.value === form.role)?.hint}</p>
        <Button type="submit" disabled={busy} className="w-full">
          {busy ? t("common.loading") : t("auth.signUp")}
        </Button>
      </form>
      <p className="mt-5 text-sm text-ink-500">
        {t("auth.haveAccount")}{" "}
        <Link className="font-semibold text-brand-700 underline-offset-4 hover:underline" to="/login">{t("auth.signIn")}</Link>
      </p>
    </AuthShell>
  );
}
