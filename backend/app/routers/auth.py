"""Registration, login, logout and account endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import AuthContext, get_auth_context, get_current_user
from ..models import PatientProfile, User
from ..schemas import AuthOut, ChangePasswordIn, LoginIn, RegisterIn, UpdateMeIn, UserOut
from ..security import hash_password, password_needs_rehash, validate_password, verify_password
from ..services import audit, rate_limit, readiness, sessions
from .common import client_ip

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=AuthOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)) -> AuthOut:
    email = payload.email.lower().strip()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with that email already exists.")

    problems = validate_password(payload.password, email=email, full_name=payload.full_name)
    if problems:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=" ".join(problems))

    user = User(
        email=email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role=payload.role,
        preferred_language=payload.preferred_language,
    )
    db.add(user)
    db.flush()
    if user.role == "patient":
        db.add(PatientProfile(user_id=user.id, timezone="Africa/Cairo"))
        db.flush()
        readiness.get_or_create_plan(db, user.id)
    db.commit()
    db.refresh(user)

    csrf = sessions.start_session(db, user, request, response)
    audit.record(db, action="auth.register", actor=user, resource_type="user",
                 resource_id=user.id, request=request, details={"role": user.role})
    return AuthOut(user=UserOut.model_validate(user), csrf_token=csrf)


@router.post("/login", response_model=AuthOut)
def login(payload: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)) -> AuthOut:
    email = payload.email.lower().strip()
    ip = client_ip(request)
    rate_limit.assert_login_allowed(db, email, ip)

    user = db.scalar(select(User).where(User.email == email))
    ok = bool(user and verify_password(user.password_hash, payload.password))
    rate_limit.record_attempt(db, email, ip, ok)

    if not ok or user is None:
        audit.record(db, action="auth.login", outcome="deny", resource_type="user",
                     resource_id=user.id if user else None, request=request,
                     details={"email": email, "reason": "invalid_credentials"})
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Email or password is incorrect.")

    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This account is disabled.")

    if password_needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
        db.commit()

    rate_limit.clear_failures(db, email, ip)
    csrf = sessions.start_session(db, user, request, response)
    audit.record(db, action="auth.login", actor=user, resource_type="user", resource_id=user.id, request=request)
    return AuthOut(user=UserOut.model_validate(user), csrf_token=csrf)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, ctx: AuthContext = Depends(get_auth_context),
           db: Session = Depends(get_db)) -> Response:
    sessions.end_session(db, ctx.session, response)
    audit.record(db, action="auth.logout", actor=ctx.user, resource_type="session",
                 resource_id=ctx.session.id, request=request)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.patch("/me", response_model=UserOut)
def update_me(payload: UpdateMeIn, request: Request, user: User = Depends(get_current_user),
              db: Session = Depends(get_db)) -> User:
    if payload.full_name is not None:
        user.full_name = payload.full_name.strip()
    if payload.preferred_language is not None:
        user.preferred_language = payload.preferred_language
    db.commit()
    db.refresh(user)
    audit.record(db, action="account.update", actor=user, resource_type="user", resource_id=user.id, request=request)
    return user


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(payload: ChangePasswordIn, request: Request, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)) -> Response:
    if not verify_password(user.password_hash, payload.current_password):
        audit.record(db, action="account.change_password", actor=user, outcome="deny",
                     request=request, details={"reason": "wrong_current_password"})
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    problems = validate_password(payload.new_password, email=user.email, full_name=user.full_name)
    if problems:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=" ".join(problems))
    user.password_hash = hash_password(payload.new_password)
    db.commit()
    sessions.revoke_all(db, user.id)
    audit.record(db, action="account.change_password", actor=user, request=request)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
