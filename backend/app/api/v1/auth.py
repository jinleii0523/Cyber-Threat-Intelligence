import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from jose import JWTError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import client_meta, get_current_user
from app.core.rate_limit import rate_limit
from app.core.security import (
    REFRESH_CLAIM,
    create_access_token,
    create_refresh_token,
    decode_token,
    verify_password,
)
from app.db.session import get_db
from app.models.users import User
from app.schemas.auth import LoginRequest, RefreshRequest, TokenPair, UserOut
from app.services.audit import record_audit

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_tokens(user: User) -> TokenPair:
    roles = user.role_names
    return TokenPair(
        access_token=create_access_token(str(user.id), roles[0] if roles else None),
        refresh_token=create_refresh_token(str(user.id)),
        expires_in=15 * 60,
    )


def _authenticate(db: Session, email: str, password: str, request: Request) -> User:
    meta = client_meta(request)
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None or not verify_password(password, user.hashed_password):
        record_audit(
            db,
            actor=None,
            action="auth.login.failed",
            resource_type="user",
            details={"email": email},
            **meta,
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Inactive user")
    record_audit(
        db,
        actor=user,
        action="auth.login",
        resource_type="user",
        resource_id=user.id,
        **meta,
    )
    db.commit()
    return user


@router.post("/login", response_model=TokenPair, dependencies=[Depends(rate_limit)])
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenPair:
    user = _authenticate(db, payload.email, payload.password, request)
    return _issue_tokens(user)


@router.post(
    "/token", response_model=TokenPair, include_in_schema=True, dependencies=[Depends(rate_limit)]
)
def login_form(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> TokenPair:
    """OAuth2 password flow (used by Swagger's Authorize button). `username` is the email."""
    user = _authenticate(db, form.username, form.password, request)
    return _issue_tokens(user)


@router.post("/refresh", response_model=TokenPair, dependencies=[Depends(rate_limit)])
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenPair:
    try:
        claims = decode_token(payload.refresh_token)
    except JWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid refresh token") from exc
    if claims.get("type") != REFRESH_CLAIM:
        raise HTTPException(status_code=401, detail="Wrong token type")
    try:
        user_id = uuid.UUID(str(claims.get("sub")))
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=401, detail="Invalid refresh token") from exc
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Unknown or inactive user")
    return _issue_tokens(user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)


@router.post("/logout")
def logout(
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    record_audit(
        db,
        actor=user,
        action="auth.logout",
        resource_type="user",
        resource_id=user.id,
        **client_meta(request),
    )
    db.commit()
    return {"detail": "Logged out"}
