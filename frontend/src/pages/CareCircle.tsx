import { useCallback, useEffect, useState } from "react";
import { api, type Relationship } from "../api";
import { useI18n } from "../i18n";
import { Alert, Badge, Button, Card, EmptyState, Field, Input, Modal, QuietAction, Spinner, useToast } from "../components/ui";

const SCOPES = ["appointments", "symptoms", "tasks", "care_instructions", "notes"] as const;

export function CareCirclePage() {
  const { t } = useI18n();
  const toast = useToast();
  const [items, setItems] = useState<Relationship[] | null>(null);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({ email: "", relationship_label: "", scopes: ["appointments", "tasks"] as string[] });

  const load = useCallback(() => {
    api.get<Relationship[]>("/patients/me/caregivers").then(setItems).catch(() => setItems([]));
  }, []);

  useEffect(() => { load(); }, [load]);

  async function invite(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api.post("/patients/me/caregivers/invite", {
        email: form.email,
        relationship_label: form.relationship_label || null,
        scopes: form.scopes,
      });
      toast.push(t("care.invite"), "success");
      setOpen(false);
      setForm({ email: "", relationship_label: "", scopes: ["appointments", "tasks"] });
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : t("errors.generic"));
    } finally {
      setBusy(false);
    }
  }

  async function setConsent(relationship: Relationship, scope: string, granted: boolean) {
    await api.patch(`/caregivers/${relationship.id}/consent`, { scope, granted });
    load();
  }

  async function revoke(relationship: Relationship) {
    await api.post(`/caregivers/${relationship.id}/revoke`);
    toast.push(t("care.revoked"), "info");
    load();
  }

  if (!items) return <Spinner label={t("common.loading")} />;

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="display text-2xl font-semibold text-ink-900">{t("care.title")}</h1>
          <p className="mt-1 max-w-xl text-sm text-ink-500">{t("care.subtitle")}</p>
        </div>
        <Button onClick={() => setOpen(true)}>{t("care.invite")}</Button>
      </header>

      {items.length === 0 ? <EmptyState title={t("care.empty")} body={t("care.accessNote")} /> : null}

      {items.map((relationship) => (
        <Card key={relationship.id} className="group">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-semibold text-ink-900">{relationship.caregiver_name}</h2>
                <Badge tone={relationship.status === "active" ? "success" : relationship.status === "pending" ? "warn" : "neutral"}>
                  {t(`care.${relationship.status}`)}
                </Badge>
              </div>
              <p className="mt-0.5 text-xs text-ink-500">
                {relationship.caregiver_email}{relationship.relationship_label ? ` · ${relationship.relationship_label}` : ""}
              </p>
            </div>
            <QuietAction
              itemName={relationship.caregiver_name}
              actionLabel={t("care.revoke")}
              confirmTitle={t("care.revoke")}
              confirmBody={t("care.revokeConfirm")}
              confirmLabel={t("care.revoke")}
              onConfirm={() => revoke(relationship)}
            />
          </div>

          <fieldset className="mt-4">
            <legend className="eyebrow">{t("care.consent")}</legend>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {SCOPES.map((scope) => {
                const granted = relationship.consents.find((consent) => consent.scope === scope)?.granted ?? false;
                return (
                  <label key={scope} className="flex items-center gap-2 rounded-lg border border-ink-200 px-3 py-2 text-sm">
                    <input
                      type="checkbox"
                      checked={granted}
                      disabled={relationship.status !== "active"}
                      onChange={(event) => void setConsent(relationship, scope, event.target.checked)}
                      className="h-4 w-4 rounded border-ink-300 accent-brand-700"
                    />
                    <span className="text-ink-700">{t(`care.scopes.${scope}`)}</span>
                  </label>
                );
              })}
            </div>
          </fieldset>
        </Card>
      ))}

      <Modal open={open} title={t("care.invite")} onClose={() => setOpen(false)}>
        <form className="space-y-4" onSubmit={invite}>
          {error ? <Alert tone="danger">{error}</Alert> : null}
          <Field label={t("care.inviteEmail")} htmlFor="ccemail">
            <Input id="ccemail" type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </Field>
          <Field label={`${t("care.relationship")} (${t("common.optional")})`} htmlFor="ccrel">
            <Input id="ccrel" value={form.relationship_label} onChange={(e) => setForm({ ...form, relationship_label: e.target.value })} />
          </Field>
          <fieldset>
            <legend className="label">{t("care.consent")}</legend>
            <div className="grid gap-2 sm:grid-cols-2">
              {SCOPES.map((scope) => (
                <label key={scope} className="flex items-center gap-2 rounded-lg border border-ink-200 px-3 py-2 text-sm">
                  <input
                    type="checkbox"
                    checked={form.scopes.includes(scope)}
                    onChange={(event) =>
                      setForm({
                        ...form,
                        scopes: event.target.checked ? [...form.scopes, scope] : form.scopes.filter((item) => item !== scope),
                      })
                    }
                    className="h-4 w-4 rounded border-ink-300 accent-brand-700"
                  />
                  <span className="text-ink-700">{t(`care.scopes.${scope}`)}</span>
                </label>
              ))}
            </div>
          </fieldset>
          <p className="text-xs text-ink-500">{t("care.accessNote")}</p>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>{t("common.cancel")}</Button>
            <Button type="submit" disabled={busy}>{busy ? t("common.loading") : t("care.invite")}</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
