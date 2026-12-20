"""
Dev mail catcher: the last console-mailer messages, so local e2e tests can
follow verification and invitation links. Mounted only when ENVIRONMENT is
development/test AND MAIL_BACKEND=console (see app/api/v1/__init__.py).
"""

from fastapi import APIRouter

from app.auth.mailer import console_outbox

router = APIRouter(prefix="/dev", tags=["system"], include_in_schema=False)


@router.get("/outbox")
async def outbox(to: str | None = None, limit: int = 20) -> list[dict[str, str]]:
    msgs = [m for m in console_outbox() if to is None or m.to == to.lower()]
    return [{"to": m.to, "subject": m.subject, "body": m.body} for m in msgs[-max(1, min(limit, 100)):]]
