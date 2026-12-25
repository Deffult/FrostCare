"""Shared care tasks between patient, caregiver and clinician."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import AnyUser
from ..models import CareTask, User
from ..schemas import TaskIn, TaskOut, TaskPatch
from ..services import access, audit, notifications
from ..utils import utcnow
from .common import resolve_patient_id

router = APIRouter(prefix="/api/patients", tags=["tasks"])


def _get_task(db: Session, patient_id: str, task_id: str) -> CareTask:
    task = db.get(CareTask, task_id)
    if task is None or task.patient_user_id != patient_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found.")
    return task


@router.get("/{patient_id}/tasks", response_model=list[TaskOut])
def list_tasks(patient_id: str, request: Request, user: User = AnyUser,
               db: Session = Depends(get_db)) -> list[CareTask]:
    pid = resolve_patient_id(patient_id, user)
    access.require_patient_access(db, user, pid, "tasks", request)
    tasks = db.scalars(
        select(CareTask).where(CareTask.patient_user_id == pid).order_by(CareTask.created_at.desc())
    ).all()
    return list(tasks)


@router.post("/{patient_id}/tasks", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(patient_id: str, payload: TaskIn, request: Request, user: User = AnyUser,
                db: Session = Depends(get_db)) -> CareTask:
    pid = resolve_patient_id(patient_id, user)
    if user.role == "patient":
        access.require_patient_self(db, user, pid, request)
    elif user.role == "caregiver":
        access.require_patient_access(db, user, pid, "tasks", request)
    else:
        access.require_patient_access(db, user, pid, "tasks", request)

    task = CareTask(
        patient_user_id=pid,
        created_by_user_id=user.id,
        assigned_to_user_id=payload.assigned_to_user_id,
        title=payload.title.strip(),
        title_ar=payload.title_ar,
        description=payload.description,
        due_at=payload.due_at,
    )
    db.add(task)
    db.commit()
    db.refresh(task)

    if task.assigned_to_user_id and task.assigned_to_user_id != user.id:
        notifications.notify(
            db,
            user_id=task.assigned_to_user_id,
            category="caregiver_task",
            title=f"New task: {task.title}",
            body=payload.description or "A new care task was assigned to you.",
            link=f"task:{task.id}",
        )
    audit.record(db, action="task.create", actor=user, resource_type="care_task",
                 resource_id=task.id, request=request, details={"assigned_to": task.assigned_to_user_id})
    return task


@router.patch("/{patient_id}/tasks/{task_id}", response_model=TaskOut)
def update_task(patient_id: str, task_id: str, payload: TaskPatch, request: Request,
                user: User = AnyUser, db: Session = Depends(get_db)) -> CareTask:
    pid = resolve_patient_id(patient_id, user)
    access.require_patient_access(db, user, pid, "tasks", request)
    task = _get_task(db, pid, task_id)
    changes = payload.model_dump(exclude_unset=True)

    if user.role == "caregiver":
        allowed = {"status"}
        if set(changes) - allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Caregivers can update task status; ask the patient to change the details.",
            )

    for field, value in changes.items():
        setattr(task, field, value)
    if changes.get("status") == "done":
        task.completed_at = utcnow()
    task.updated_at = utcnow()
    db.commit()
    db.refresh(task)

    audit.record(db, action="task.update", actor=user, resource_type="care_task",
                 resource_id=task.id, request=request, details={"fields": list(changes)})
    if changes.get("status") == "done" and task.created_by_user_id != user.id:
        notifications.notify(
            db,
            user_id=task.created_by_user_id,
            category="caregiver_task",
            title=f"Task completed: {task.title}",
            body=f"{user.full_name} marked this task as done.",
            link=f"task:{task.id}",
        )
    return task
