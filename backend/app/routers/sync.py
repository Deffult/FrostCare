"""Offline synchronisation for symptom drafts.

Every client draft carries a UUID. The server treats that UUID as an idempotency
key, so a retry after a dropped connection cannot create a duplicate entry.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import PatientUser
from ..models import SymptomEntry, SyncEvent, User
from ..schemas import SyncItemResult, SyncOut, SyncSymptomIn
from ..services import audit, notifications
from ..utils import utcnow

router = APIRouter(prefix="/api/sync", tags=["sync"])


@router.post("/symptoms", response_model=SyncOut)
def sync_symptoms(items: list[SyncSymptomIn], request: Request, user: User = PatientUser,
                  db: Session = Depends(get_db)) -> SyncOut:
    results: list[SyncItemResult] = []

    for item in items:
        existing_entry = db.scalar(
            select(SymptomEntry).where(SymptomEntry.client_uuid == item.client_uuid)
        )
        if existing_entry is not None:
            results.append(
                SyncItemResult(
                    client_uuid=item.client_uuid,
                    status="duplicate",
                    symptom_id=existing_entry.id if existing_entry.patient_user_id == user.id else None,
                )
            )
            continue

        try:
            entry = SymptomEntry(
                patient_user_id=user.id,
                name=item.name.strip(),
                severity=item.severity,
                onset_at=item.onset_at,
                pattern=item.pattern,
                notes=item.notes,
                client_uuid=item.client_uuid,
                source="offline_sync",
            )
            db.add(entry)
            db.flush()
            db.add(
                SyncEvent(
                    user_id=user.id,
                    client_uuid=item.client_uuid,
                    entity_type="symptom_entry",
                    payload=item.model_dump(mode="json"),
                    status="synced",
                    synced_at=utcnow(),
                )
            )
            db.commit()
            results.append(SyncItemResult(client_uuid=item.client_uuid, status="synced", symptom_id=entry.id))
        except Exception as exc:  # pragma: no cover - defensive path
            db.rollback()
            db.add(
                SyncEvent(
                    user_id=user.id,
                    client_uuid=item.client_uuid,
                    entity_type="symptom_entry",
                    payload=item.model_dump(mode="json"),
                    status="failed",
                    error=str(exc)[:255],
                )
            )
            db.commit()
            notifications.notify(
                db,
                user_id=user.id,
                category="sync_failure",
                title="A saved symptom entry could not be uploaded",
                body="It is still saved on this device. FrostCare will try again, or you can retry from the journal.",
                link="sync",
            )
            results.append(SyncItemResult(client_uuid=item.client_uuid, status="failed", error="Upload failed"))

    audit.record(db, action="sync.symptoms", actor=user, resource_type="sync_event", request=request,
                 details={"count": len(items), "results": [r.status for r in results]})
    return SyncOut(results=results)


@router.get("/events")
def list_events(request: Request, user: User = PatientUser, db: Session = Depends(get_db),
                limit: int = 50) -> list[dict]:
    events = db.scalars(
        select(SyncEvent).where(SyncEvent.user_id == user.id).order_by(SyncEvent.created_at.desc()).limit(limit)
    ).all()
    return [
        {
            "id": e.id,
            "client_uuid": e.client_uuid,
            "entity_type": e.entity_type,
            "status": e.status,
            "error": e.error,
            "created_at": e.created_at,
            "synced_at": e.synced_at,
        }
        for e in events
    ]
