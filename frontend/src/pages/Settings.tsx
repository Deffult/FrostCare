import { useEffect, useState } from "react";
import { api, type Profile } from "../api";
import { useAuth } from "../auth";
import { useI18n } from "../i18n";
import { Alert, Button, Card, Field, Input, SectionTitle, Spinner, useToast } from "../components/ui";

export function SettingsPage() {
  const { user } = useAuth();
  const { t, lang, setLang } = useI18n();
  const toast = useToast();
  const [profile, setProfile] = useState<Profile | null>(null);
  const [passwords, setPasswords] = useState({ current: "", next: "" });
  const [error, setError] = useState<string | null>(null);
  const isPatient = user?.role === "patient";

  useEffect(() => {
    if (!isPatient) return;
    api.get<Profile>("/patients/me/profile").then(setProfile).catch(() => undefined);
  }, [isPatient]);

  async function saveProfile(event: React.FormEvent) {
    event.preventDefault();
    if (!profile) return;
    const updated = await api.patch<Profile>("/patients/me/profile", {
      city: profile.city,
      latitude: profile.latitude,
      longitude: profile.longitude,
      treatment_context: profile.treatment_context,
      treatment_phase: profile.treatment_phase,
      emergency_contact_name: profile.emergency_contact_name,
      emergency_contact_phone: profile.emergency_contact_phone,
    });
    setProfile(updated);
    toast.push(t("settings.saved"), "success");
  }

  async function changePassword(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await api.post("/auth/password", { current_password: passwords.current, new_password: passwords.next });
      toast.push(t("settings.passwordChanged"), "success");
      setPasswords({ current: "", next: "" });
    } catch (err) {
      setError(err instanceof Error ? err.message : t("errors.generic"));
    }
  }

  if (isPatient && !profile) return <Spinner label={t("common.loading")} />;

  return (
    <div className="space-y-5">
      <header>
        <h1 className="display text-2xl font-semibold text-ink-900">{t("settings.title")}</h1>
        <p className="mt-1 text-sm text-ink-500">{t("settings.subtitle")}</p>
      </header>

      <Card>
        <SectionTitle title={t("common.language")} />
        <div className="flex gap-2">
          {(["en", "ar"] as const).map((option) => (
            <Button key={option} variant={lang === option ? "primary" : "secondary"} onClick={() => setLang(option)}>
              {option === "en" ? t("common.english") : t("common.arabic")}
            </Button>
          ))}
        </div>
        <p className="mt-3 text-xs text-ink-500">{user?.email} · {t(`roles.${user?.role ?? "patient"}`)}</p>
      </Card>

      {isPatient && profile ? (
        <Card>
          <SectionTitle title={t("settings.profile")} />
          <form className="grid gap-4 sm:grid-cols-2" onSubmit={saveProfile}>
            <Field label={t("settings.context")} htmlFor="pctx">
              <Input id="pctx" value={profile.treatment_context ?? ""} onChange={(e) => setProfile({ ...profile, treatment_context: e.target.value })} />
            </Field>
            <Field label={t("settings.phase")} htmlFor="pphase">
              <Input id="pphase" value={profile.treatment_phase ?? ""} onChange={(e) => setProfile({ ...profile, treatment_phase: e.target.value })} />
            </Field>
            <Field label={t("settings.city")} htmlFor="pcity">
              <Input id="pcity" value={profile.city ?? ""} onChange={(e) => setProfile({ ...profile, city: e.target.value })} />
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Lat" htmlFor="plat">
                <Input id="plat" type="number" step="0.0001" value={profile.latitude ?? ""} onChange={(e) => setProfile({ ...profile, latitude: e.target.value ? Number(e.target.value) : null })} />
              </Field>
              <Field label="Lon" htmlFor="plon">
                <Input id="plon" type="number" step="0.0001" value={profile.longitude ?? ""} onChange={(e) => setProfile({ ...profile, longitude: e.target.value ? Number(e.target.value) : null })} />
              </Field>
            </div>
            <Field label={t("settings.emergencyName")} htmlFor="pem">
              <Input id="pem" value={profile.emergency_contact_name ?? ""} onChange={(e) => setProfile({ ...profile, emergency_contact_name: e.target.value })} />
            </Field>
            <Field label={t("settings.emergencyPhone")} htmlFor="pemphone">
              <Input id="pemphone" value={profile.emergency_contact_phone ?? ""} onChange={(e) => setProfile({ ...profile, emergency_contact_phone: e.target.value })} />
            </Field>
            <div className="sm:col-span-2">
              <Button type="submit">{t("settings.saveProfile")}</Button>
            </div>
          </form>
        </Card>
      ) : null}

      <Card>
        <SectionTitle title={t("settings.password")} />
        <form className="grid max-w-md gap-3" onSubmit={changePassword}>
          {error ? <Alert tone="danger">{error}</Alert> : null}
          <Field label={t("settings.currentPassword")} htmlFor="cpw">
            <Input id="cpw" type="password" required value={passwords.current} onChange={(e) => setPasswords({ ...passwords, current: e.target.value })} autoComplete="current-password" />
          </Field>
          <Field label={t("settings.newPassword")} htmlFor="npw" hint={t("auth.passwordHint")}>
            <Input id="npw" type="password" required value={passwords.next} onChange={(e) => setPasswords({ ...passwords, next: e.target.value })} autoComplete="new-password" />
          </Field>
          <Button type="submit" variant="secondary">{t("settings.password")}</Button>
        </form>
      </Card>
    </div>
  );
}
