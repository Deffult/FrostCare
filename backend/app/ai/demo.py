"""Deterministic, rule-based demo explainer.

This is NOT a language model. It is an extractive simplifier so the product can be
demonstrated end to end without an API key. Every response it produces is labelled
`mode: "demo"` and carries a mock notice that the UI shows prominently.
"""
from __future__ import annotations

import re

from .base import ExplainRequest, ProviderResult

GLOSSARY: dict[str, dict[str, str]] = {
    "neutropenia": {
        "en": "a low count of white blood cells called neutrophils, which fight infection",
        "ar": "انخفاض عدد كريات الدم البيضاء المسؤولة عن مقاومة العدوى",
    },
    "chemotherapy": {
        "en": "medicine given to treat cancer",
        "ar": "دواء يُعطى لعلاج السرطان",
    },
    "radiotherapy": {
        "en": "treatment that uses radiation aimed at cancer cells",
        "ar": "علاج يستخدم الإشعاع لاستهداف الخلايا السرطانية",
    },
    "platelets": {
        "en": "small blood cells that help stop bleeding",
        "ar": "خلايا دموية صغيرة تساعد على وقف النزيف",
    },
    "haemoglobin": {
        "en": "the part of red blood cells that carries oxygen",
        "ar": "الجزء من كريات الدم الحمراء الذي ينقل الأكسجين",
    },
    "hemoglobin": {
        "en": "the part of red blood cells that carries oxygen",
        "ar": "الجزء من كريات الدم الحمراء الذي ينقل الأكسجين",
    },
    "febrile": {"en": "having a fever", "ar": "وجود حُمّى"},
    "antiemetic": {
        "en": "a medicine that helps with nausea and vomiting",
        "ar": "دواء يساعد في تقليل الغثيان والقيء",
    },
    "mucositis": {
        "en": "soreness or sores inside the mouth and throat",
        "ar": "التهاب أو تقرحات داخل الفم والحلق",
    },
    "neuropathy": {
        "en": "tingling, numbness or pain in hands or feet",
        "ar": "تنميل أو وخز أو ألم في اليدين أو القدمين",
    },
    "hydration": {
        "en": "keeping enough fluids in the body",
        "ar": "الحفاظ على كمية كافية من السوائل في الجسم",
    },
    "anc": {
        "en": "absolute neutrophil count, a blood test result",
        "ar": "العدد المطلق للعدلات، وهو نتيجة تحليل دم",
    },
    "cbc": {"en": "complete blood count, a common blood test", "ar": "تحليل صورة الدم الكاملة"},
}

IMPERATIVE_EN = (
    "take", "drink", "avoid", "call", "contact", "bring", "check", "record",
    "wash", "apply", "keep", "do not", "don't", "wear", "rest", "measure",
    "attend", "inform", "use", "clean", "report", "note", "book", "carry",
)
IMPERATIVE_AR = (
    "خذ", "تناول", "اشرب", "تجنب", "اتصل", "أحضر", "تحقق", "سجل", "اغسل",
    "لا ", "ارتد", "راجع", "أبلغ", "استخدم", "نظف", "احمل", "قِس", "قس ",
)

CLARIFY_EN = (
    "as discussed", "plan discussed", "discussed at your", "discussed with",
    "see attached", "per protocol", "as needed", "prn",
    "as directed", "the usual", "as before", "see overleaf", "as above",
)
CLARIFY_AR = ("كما اتفقنا", "انظر المرفق", "حسب البروتوكول", "عند الحاجة", "كما هو موضح")


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]


DETAIL_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s?(?:mg|mcg|µg|g|ml|mL|units?|tablets?|capsules?)\b|"
    r"\b\d{1,2}:\d{2}\b|\b\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?\b|"
    r"\b\d+(?:\.\d+)?\s?(?:C|°C)\b|\b\d+\s?(?:litre|liter|أيام|لتر|ساعة)\b",
    re.IGNORECASE,
)


def _has_critical_detail(sentence: str) -> bool:
    return bool(DETAIL_RE.search(sentence))


def _is_imperative(sentence: str, language: str) -> bool:
    low = sentence.lower()
    verbs = IMPERATIVE_AR if language == "ar" else IMPERATIVE_EN
    return any(low.startswith(v) or f" {v}" in f" {low}" for v in verbs)


def _needs_clarification(sentence: str, language: str) -> str | None:
    low = sentence.lower()
    markers = CLARIFY_AR if language == "ar" else CLARIFY_EN
    for marker in markers:
        if marker in low:
            return (
                "The original text points to information that is not included in the supplied material."
                if language != "ar"
                else "النص الأصلي يشير إلى معلومات غير موجودة في المادة المقدَّمة."
            )
    if re.search(r"\b[A-Z]{3,}\b", sentence) and language != "ar":
        return "The original text uses an abbreviation that the supplied material does not define."
    return None


class DemoExplainerProvider:
    name = "demo"
    model = "rule-based-simplifier-v1"
    mode = "demo"

    def explain(self, request: ExplainRequest) -> ProviderResult:
        language = request.language
        sentences = _sentences(request.source_text)
        terms = []
        for term, meaning in GLOSSARY.items():
            if re.search(rf"\b{re.escape(term)}\b", request.source_text, re.IGNORECASE):
                terms.append(
                    {"term": term, "explanation": meaning["ar" if language == "ar" else "en"]}
                )

        checklist = [
            {"text": s, "source_sentence": s} for s in sentences if _is_imperative(s, language)
        ]

        unclear = []
        for s in sentences:
            reason = _needs_clarification(s, language)
            if reason:
                unclear.append({"text": s, "reason": reason})

        lead = sentences[0] if sentences else request.source_text.strip()
        # Extractive summaries must not drop doses, times or dates, so every sentence
        # that carries one is quoted in the summary as well.
        detail_sentences = [
            s for s in sentences[1:]
            if _has_critical_detail(s)
        ]
        if language == "ar":
            details = (" " + " ".join(detail_sentences)) if detail_sentences else ""
            summary = (
                f"باختصار، التعليمات التي قدّمها فريق رعايتك تقول: {lead}{details} "
                "هذا الشرح مبسّط من النص الأصلي نفسه، ولا يضيف أي تعليمات جديدة."
            )
            questions = [
                "ما الذي ينبغي أن أفعله إذا ظهرت أعراض جديدة بين المواعيد؟",
                "هل توجد تفاصيل في التعليمات تحتاج توضيحًا من فريق الرعاية؟",
            ]
            mock_notice = (
                "وضع العرض التجريبي: هذا الشرح أنتجه مُبسِّط قائم على قواعد ثابتة، "
                "وليس نموذجًا لغويًا. لا يوجد مفتاح واجهة برمجة تطبيقات مُهيأ."
            )
        else:
            details = (" " + " ".join(detail_sentences)) if detail_sentences else ""
            summary = (
                f"In short, the instructions your care team provided say: {lead}{details} "
                "This explanation is a simplification of that same text and does not add new instructions."
            )
            questions = [
                "What should I do if I notice a new symptom between appointments?",
                "Is there anything in these instructions you would like me to go through with you?",
            ]
            mock_notice = (
                "Demo mode: this explanation was produced by a deterministic rule-based simplifier, "
                "not by a language model. No AI provider key is configured."
            )

        output = {
            "summary": summary,
            "plain_language_terms": terms,
            "checklist": checklist,
            "unclear_statements": unclear,
            "questions_for_care_team": questions,
            "contact_care_team": True,
            "mock_notice": mock_notice,
        }
        return ProviderResult(output=output, provider=self.name, model=self.model, mode=self.mode)
