import logging
import uuid

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from jose import JWTError

from app.core.security import ACCESS_CLAIM, decode_token
from app.db.session import SessionLocal
from app.models.users import User
from app.services.realtime import alert_stream

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])


def _user_from_token(token: str) -> User | None:
    try:
        claims = decode_token(token)
    except JWTError:
        return None
    if claims.get("type") != ACCESS_CLAIM:
        return None
    try:
        user_id = uuid.UUID(str(claims.get("sub")))
    except (ValueError, TypeError):
        return None
    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        if user is not None:
            db.expunge(user)
        return user if user and user.is_active else None
    finally:
        db.close()


@router.websocket("/ws/alerts")
async def alerts_ws(websocket: WebSocket, token: str | None = Query(default=None)) -> None:
    """Live alert stream. Auth via `?token=<access JWT>` (browsers cannot set WS headers)."""
    if not token:
        await websocket.close(code=4401)
        return
    user = _user_from_token(token)
    if user is None:
        await websocket.close(code=4401)
        return

    await websocket.accept()
    await websocket.send_json({"event": "connected", "user": user.email})
    try:
        async for payload in alert_stream():
            await websocket.send_json(payload)
    except WebSocketDisconnect:
        pass
    except Exception as exc:  # noqa: BLE001 - e.g. Redis down
        logger.warning("alerts websocket closed: %s", exc)
        try:
            await websocket.close(code=1011)
        except Exception:  # noqa: BLE001 - socket may already be closed
            logger.debug("websocket already closed during error shutdown")
