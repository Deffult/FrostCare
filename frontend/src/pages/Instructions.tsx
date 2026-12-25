import { useCallback, useEffect, useMemo, useState } from "react";
import { api, ApiError, type AiStatus, type Explanation, type Instruction } from "../api";
import { useI18n } from "../i18n";
import { Alert, Badge, Button, Card, EmptyState, Spinner } from "../components/ui";

const PRESERVE = /(\b\d+(?:[.,]\d+)?\s?(?:mg|mcg|µg|g|ml|mL|units?|tablets?|capsules?)\b|\b\d{1,2}:\d{2}\b|\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b|\b\d+(?:\.\d+)?\s?(?:C|°C)\b)/g;

function Highlighted({ text }: { text: string }) {
  const parts = text.split(PRESERVE);
  return (
    <>
      {parts.map((part, index) =>
        index % 2 === 1 ? (
          <mark key={index} className="rounded bg-ember-100 px-1 font-semibold text-ember-700 tnum">{part}</mark>
        ) : (
          <span key={index}>{part}</span>
        ),
      )}
    </>
  );
}

export function InstructionsPage() {
  const { t, lang } = useI18n();
  const [instructions, setInstructions] = useState<Instruction[] | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [explanation, setExplanation] = useState<Explanation | null>(null);
  const [aiStatus, setAiStatus] = useState<AiStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.get<Instruction[]>("/patients/me/instructions"), api.get<AiStatus>("/ai/status")])
      .then(([items, status]) => {
        setInstructions(items);
        setAiStatus(status);
        setSelectedId(items[0]?.id ?? null);
      })
      .catch(() => setError(t("errors.generic")));
  }, [t]);

  useEffect(() => {
    if (!selectedId) return;
    setExplanation(null);
    api.get<Explanation[]>(`/instructions/${selectedId}/explanations`)
      .then((items) => setExplanation(items[0] ?? null))
      .catch(() => undefined);
  }, [selectedId]);

  const selected = useMemo(
    () => instructions?.find((item) => item.id === selectedId) ?? null,
    [instructions, selectedId],
  );

  const explain = useCallback(async () => {
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      const result = await api.post<Explanation>(`/instructions/${selected.id}/explain`, { language: lang });
      setExplanation(result);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t("instructions.error"));
    } finally {
      setBusy(false);
    }
  }, [selected, t]);

  if (error && !instructions) return <EmptyState title={error} />;
  if (!instructions) return <Spinner label={t("common.loading")} />;
  if (instructions.length === 0) return <EmptyState title={t("instructions.noInstructions")} />;

  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="display text-2xl font-semibold text-ink-900">{t("instructions.title")}</h1>
          <p className="mt-1 text-sm text-ink-500">{t("instructions.subtitle")}</p>
        </div>
        <div className="flex items-center gap-2">
          {aiStatus ? (
            <Badge tone={aiStatus.mode === "demo" ? "warn" : "brand"}>
              {aiStatus.mode === "demo" ? t("instructions.demoMode") : t("instructions.liveMode")}
            </Badge>
          ) : null}
          <Button onClick={explain} disabled={busy}>
            {busy ? t("instructions.explaining") : t("instructions.explain")}
          </Button>
        </div>
      </header>

      {instructions.length > 1 ? (
        <div className="flex flex-wrap gap-2">
          {instructions.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setSelectedId(item.id)}
              className={`rounded-full border px-3 py-1.5 text-xs font-medium ${
                item.id === selectedId ? "border-brand-600 bg-brand-50 text-brand-800" : "border-ink-200 bg-white text-ink-600"
              }`}
            >
              {item.title}
            </button>
          ))}
        </div>
      ) : null}

      {error ? <Alert tone="danger">{error}</Alert> : null}
      {aiStatus?.mode === "demo" ? <Alert tone="warn" title={t("instructions.demoMode")}>{aiStatus.notice}</Alert> : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="bg-[#fbfaf7]">
          <div className="mb-3 flex items-center justify-between">
            <p className="eyebrow">{t("instructions.original")}</p>
            <Badge tone="neutral">{selected?.language.toUpperCase()}</Badge>
          </div>
          <h2 className="display text-lg font-semibold text-ink-900">{selected ? (lang === "ar" && selected.title_ar ? selected.title_ar : selected.title) : ""}</h2>
          <div className="mt-3 whitespace-pre-line text-[15px] leading-7 text-ink-800" dir={selected?.language === "ar" ? "rtl" : "ltr"}>
            {selected ? <Highlighted text={lang === "ar" && selected.body_text_ar ? selected.body_text_ar : selected.body_text} /> : null}
          </div>
        </Card>

        <Card>
          <div className="mb-3 flex items-center justify-between">
            <p className="eyebrow">{t("instructions.simpler")}</p>
            {explanation ? (
              <div className="flex items-center gap-1.5">
                <Badge tone="brand">{t("instructions.aiGenerated")}</Badge>
                <Badge tone={explanation.mode === "demo" ? "warn" : "success"}>
                  {explanation.mode === "demo" ? t("instructions.demoMode") : t("instructions.liveMode")}
                </Badge>
              </div>
            ) : null}
          </div>

          {!explanation ? (
            <EmptyState title={t("instructions.explain")} body={t("instructions.disclaimer")} action={<Button onClick={explain} disabled={busy}>{t("instructions.explain")}</Button>} />
          ) : (
            <div className="space-y-4">
              {explanation.status === "needs_review" ? (
                <Alert tone="warn" title={t("instructions.needsReview")}>
                  {t("instructions.flags")}: {explanation.safety_flags.filter((f) => f.severity === "high").length}
                </Alert>
              ) : null}
              <p className="whitespace-pre-line text-[15px] leading-7 text-ink-800">
                <Highlighted text={explanation.output.summary} />
              </p>

              {explanation.output.checklist.length > 0 ? (
                <div>
                  <p className="eyebrow">{t("instructions.checklist")}</p>
                  <ul className="mt-2 space-y-1.5">
                    {explanation.output.checklist.map((item, index) => (
                      <li key={index} className="flex items-start gap-2 text-sm text-ink-700">
                        <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-ember-500" aria-hidden="true" />
                        <span><Highlighted text={item.text} /></span>
                      </li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {explanation.output.plain_language_terms.length > 0 ? (
                <div>
                  <p className="eyebrow">{t("instructions.terms")}</p>
                  <dl className="mt-2 space-y-1.5 text-sm">
                    {explanation.output.plain_language_terms.map((term) => (
                      <div key={term.term} className="flex flex-wrap gap-x-2">
                        <dt className="font-semibold text-ink-900">{term.term}</dt>
                        <dd className="text-ink-600">— {term.explanation}</dd>
                      </div>
                    ))}
                  </dl>
                </div>
              ) : null}

              {explanation.output.unclear_statements.length > 0 ? (
                <div className="rounded-xl border border-amber-200 bg-amber-50 p-3">
                  <p className="eyebrow text-amber-800">{t("instructions.unclear")}</p>
                  <ul className="mt-2 space-y-1 text-sm text-amber-900">
                    {explanation.output.unclear_statements.map((item, index) => (
                      <li key={index}>&ldquo;{item.text}&rdquo; — {item.reason}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              {explanation.output.questions_for_care_team.length > 0 ? (
                <div>
                  <p className="eyebrow">{t("instructions.questions")}</p>
                  <ul className="mt-2 list-disc space-y-1 ps-5 text-sm text-ink-700">
                    {explanation.output.questions_for_care_team.map((question, index) => (
                      <li key={index}>{question}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              <div className="rule pt-3">
                <p className="text-xs font-medium text-ink-600">{explanation.output.disclaimer}</p>
                <p className="mt-1 text-xs text-ink-500">{t("instructions.notReviewed")} {t("instructions.contactTeam")}</p>
                {explanation.output.mock_notice ? (
                  <p className="mt-2 rounded-lg bg-ink-900/90 px-3 py-2 text-[11px] text-frost-100">{explanation.output.mock_notice}</p>
                ) : null}
                <p className="mt-2 text-[11px] text-ink-400 tnum">
                  {t("instructions.provider")}: {explanation.provider} · {explanation.model ?? "—"} · {explanation.latency_ms ?? 0} ms
                </p>
              </div>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
