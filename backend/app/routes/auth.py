"""
Authentication, Session Tokens, and RBAC User Management Routes.
"""
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db, User
from app.database.session import safe_commit
from app.services.auth import (
    AuthenticatedUser,
    create_access_token,
    get_current_user,
    hash_password,
    is_auth_enabled,
    require_admin,
    verify_password,
)
from app.services.logging_config import audit_log

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=120)
    password: str = Field(..., min_length=1, max_length=256)


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: AuthenticatedUser


class UserCreateRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=120)
    full_name: str = Field("", max_length=200)
    password: str = Field(..., min_length=8, max_length=256)
    role: str = Field("analyst", pattern="^(admin|analyst|viewer)$")


class UserSummary(BaseModel):
    id: str
    username: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


@router.get("/status")
def auth_status(db: Session = Depends(get_db)):
    """Public endpoint reporting whether server authentication is enabled & users exist."""
    user_count = db.query(User).count()
    return {
        "auth_enabled": is_auth_enabled(),
        "bootstrap_required": is_auth_enabled() and user_count == 0,
    }


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Authenticate company user via PBKDF2-HMAC-SHA256 hash and issue signed session token."""
    client_ip = request.client.host if request.client else ""
    user_row = db.query(User).filter(User.username == payload.username.strip()).first()
    if not user_row or not user_row.is_active or not verify_password(payload.password, user_row.password_hash):
        audit_log("auth.login_failed", actor=payload.username.strip(), status="denied", client_ip=client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    principal = AuthenticatedUser(
        user_id=user_row.id,
        username=user_row.username,
        full_name=user_row.full_name,
        role=user_row.role,
        is_active=user_row.is_active,
    )
    token = create_access_token(principal)
    audit_log("auth.login", actor=principal.username, status="success", client_ip=client_ip, details={"role": principal.role})
    return LoginResponse(access_token=token, user=principal)


@router.get("/me", response_model=AuthenticatedUser)
def get_me(current_user: AuthenticatedUser = Depends(get_current_user)):
    """Return active authenticated user profile & role."""
    return current_user


@router.get("/users", response_model=List[UserSummary])
def list_users(
    current_user: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    rows = db.query(User).order_by(User.created_at.asc()).all()
    return [
        UserSummary(
            id=r.id,
            username=r.username,
            full_name=r.full_name,
            role=r.role,
            is_active=r.is_active,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/users", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    existing = db.query(User).filter(User.username == payload.username.strip()).first()
    if existing:
        raise HTTPException(status_code=409, detail="Username already exists.")
    row = User(
        username=payload.username.strip(),
        full_name=payload.full_name.strip(),
        role=payload.role,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(row)
    safe_commit(db)
    db.refresh(row)
    audit_log(
        "auth.user_created",
        actor=current_user.username,
        status="success",
        client_ip=request.client.host if request.client else "",
        details={"target_user": row.username, "role": row.role},
    )
    return UserSummary(
        id=row.id,
        username=row.username,
        full_name=row.full_name,
        role=row.role,
        is_active=row.is_active,
        created_at=row.created_at,
    )


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: str,
    request: Request,
    current_user: AuthenticatedUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if user_id == current_user.user_id:
        raise HTTPException(status_code=400, detail="Cannot delete the currently logged-in administrator.")
    row = db.query(User).filter(User.id == user_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="User not found.")
    db.delete(row)
    safe_commit(db)
    audit_log(
        "auth.user_deleted",
        actor=current_user.username,
        status="success",
        client_ip=request.client.host if request.client else "",
        details={"deleted_user": row.username},
    )
    return None
