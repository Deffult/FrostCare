"""Winter readiness checklist. Practical preparation only; never clinical inference."""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ..models import ReadinessPlan

DEFAULT_ITEMS: list[dict[str, Any]] = [
    {
        "key": "transport",
        "label_en": "Confirm how you will travel to your next appointment",
        "label_ar": "تأكد من وسيلة الانتقال إلى موعدك القادم",
    },
    {
        "key": "clothing",
        "label_en": "Prepare warm clothing and layers for treatment days",
        "label_ar": "جهّز ملابس دافئة وطبقات إضافية لأيام العلاج",
    },
    {
        "key": "instructions",
        "label_en": "Re-read the care instructions your care team gave you",
        "label_ar": "أعد قراءة تعليمات الرعاية التي أعطاها لك فريقك",
    },
    {
        "key": "emergency_contact",
        "label_en": "Confirm your emergency contact details are current",
        "label_ar": "تأكد من أن بيانات جهة الاتصال في الطوارئ محدّثة",
    },
    {
        "key": "documents",
        "label_en": "Prepare appointment documents and your treatment card",
        "label_ar": "جهّز أوراق الموعد وبطاقة العلاج",
    },
    {
        "key": "weather",
        "label_en": "Check the weather before you travel",
        "label_ar": "تحقق من حالة الطقس قبل السفر",
    },
    {
        "key": "phone",
        "label_en": "Charge your phone and keep your care team's number handy",
        "label_ar": "اشحن هاتفك واحتفظ برقم فريق الرعاية في متناول يدك",
    },
    {
        "key": "drink",
        "label_en": "Pack a water bottle and a warm drink for the journey",
        "label_ar": "خذ معك زجاجة ماء ومشروبًا دافئًا للطريق",
    },
]


def _fresh_items() -> list[dict[str, Any]]:
    return [
        {**item, "done": False, "done_at": None}
        for item in DEFAULT_ITEMS
    ]


def get_or_create_plan(db: Session, patient_user_id: str) -> ReadinessPlan:
    plan = db.query(ReadinessPlan).filter(ReadinessPlan.patient_user_id == patient_user_id).one_or_none()
    if plan is None:
        plan = ReadinessPlan(patient_user_id=patient_user_id, items=_fresh_items())
        db.add(plan)
        db.commit()
        db.refresh(plan)
    return plan


def merge_items(existing: list[dict[str, Any]], submitted: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the configured checklist, apply the submitted done state by key."""
    done_by_key = {item["key"]: item for item in submitted}
    merged = []
    for item in existing:
        submitted_item = done_by_key.get(item["key"])
        if submitted_item is not None:
            merged.append({**item, "done": bool(submitted_item.get("done")), "done_at": item.get("done_at")})
        else:
            merged.append(item)
    # Unknown keys are rejected rather than silently added.
    known = {item["key"] for item in existing}
    unknown = [key for key in done_by_key if key not in known]
    if unknown:
        raise ValueError(f"Unknown checklist items: {', '.join(unknown)}")
    return merged


def serialize(plan: ReadinessPlan) -> dict[str, Any]:
    items = plan.items or []
    completed = sum(1 for item in items if item.get("done"))
    return {
        "patient_user_id": plan.patient_user_id,
        "items": items,
        "completed": completed,
        "total": len(items),
        "updated_at": plan.updated_at,
    }
