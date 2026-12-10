import uuid

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError
from sqlalchemy.orm import Session

from app.core.security import ACCESS_CLAIM, decode_token
from app.db.session import get_db
from app.models.users import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token", auto_error=False)


def credentials_error(detail: str = "Could not validate credentials") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not token:
        raise credentials_error("Not authenticated")
    try:
        payload = decode_token(token)
    except JWTError as exc:
        raise credentials_error() from exc
    if payload.get("type") != ACCESS_CLAIM:
        raise credentials_error("Wrong token type")
    try:
        user_id = uuid.UUID(str(payload.get("sub")))
    except (ValueError, TypeError) as exc:
        raise credentials_error() from exc
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise credentials_error("Inactive or unknown user")
    return user


def require_permissions(*names: str):
    """Dependency factory: the user needs at least one of the named permissions."""

    def checker(user: User = Depends(get_current_user)) -> User:
        if not any(user.has_permission(name) for name in names):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing permission: {' or '.join(names)}",
            )
        return user

    return checker


def client_meta(request: Request) -> dict:
    return {
        "ip_address": request.client.host if request.client else None,
        "user_agent": request.headers.get("user-agent"),
    }


def correlation_id(request: Request) -> str | None:
    return request.headers.get("x-correlation-id") or getattr(request.state, "correlation_id", None)
