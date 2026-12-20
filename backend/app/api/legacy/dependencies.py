"""
Authentication for the legacy /api routes (deprecated; removed in M3-08).

Uses the same /v1 browser session as everything else: the session cookie,
plus a valid X-CSRF-Token on writes. The old bearer-JWT login was retired in
M2 because it bypassed email verification and two-factor authentication.
"""
from fastapi import Depends, HTTPException, Request, Response, status

from app.auth.sessions import MUTATING, csrf_ok, load_session
from app.db.db_manager import db_manager
from app.core.logging import get_logger

logger = get_logger(__name__)


async def get_current_user(request: Request, response: Response):
    """Validate the session cookie and return the user as a dict."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
    )
    session = await load_session(request, response)
    if session is None:
        raise credentials_exception
    if request.method in MUTATING and not csrf_ok(request, session):
        raise HTTPException(status_code=403, detail="Missing or invalid X-CSRF-Token header")

    try:
        user = await db_manager.fetch_one(
            "SELECT id, email, full_name, is_active, is_superuser FROM users WHERE id = :id",
            {"id": session.user_id},
        )
    except Exception:
        logger.exception("fetch_user_failed")
        raise credentials_exception
    if user is None:
        raise credentials_exception
    return {"id": user[0], "email": user[1], "full_name": user[2], "is_active": user[3], "is_superuser": user[4]}


async def get_current_active_user(current_user: dict = Depends(get_current_user)):
    """Ensure the user is active."""
    if not current_user["is_active"]:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user
