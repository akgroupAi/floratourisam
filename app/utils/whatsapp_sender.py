"""WhatsApp sender (Meta WhatsApp Cloud API).

Sends template messages and writes an audit record to ``whatsapp_logs``,
mirroring ``email_sender.send_email``: best-effort, never raises, always logs.

Usage::

    await send_whatsapp_template(
        db=db,
        to_phone=user.phone,
        template_name=settings.WHATSAPP_WELCOME_TEMPLATE,
        body_params=[user.full_name],
        category="registration",
        user_id=user.id,
    )

Business-initiated messages must use a template approved in Meta Business
Manager. The number of ``body_params`` must match the template's {{n}} slots.
"""

import re
import uuid as _uuid
from datetime import datetime, timezone
from typing import List, Optional

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import get_logger
from app.models.system import WhatsAppLog

logger = get_logger(__name__)

# E.164: '+', then 8–15 digits, first digit non-zero.
_E164_RE = re.compile(r"^\+[1-9]\d{7,14}$")


def normalize_phone(raw: Optional[str], default_country_code: Optional[str] = None) -> Optional[str]:
    """Turn a user-typed phone number into E.164 (``+919876543210``).

    Accepts spaces, dashes, dots and brackets; a leading ``00`` is treated as
    ``+``; a bare national number (no ``+``) gets the default country code,
    with a single leading trunk ``0`` dropped (``09876543210`` -> ``+919876543210``).
    Returns None if the result is not a plausible E.164 number.
    """
    if not raw:
        return None
    cc = (default_country_code or settings.WHATSAPP_DEFAULT_COUNTRY_CODE).lstrip("+")

    value = re.sub(r"[\s\-\.\(\)]", "", raw.strip())
    if value.startswith("00"):
        value = "+" + value[2:]
    if not value.startswith("+"):
        if not value.isdigit():
            return None
        if value.startswith("0"):
            value = value[1:]
        # Already includes the country code (e.g. 919876543210 for India)
        if value.startswith(cc) and len(value) > 10:
            value = "+" + value
        else:
            value = "+" + cc + value

    return value if _E164_RE.match(value) else None


async def _post_template(to: str, template_name: str, language: str, body_params: List[str]) -> tuple[bool, Optional[str], Optional[str]]:
    """Call the Cloud API. Returns (success, provider_message_id, error)."""
    if not settings.WHATSAPP_ACCESS_TOKEN or not settings.WHATSAPP_PHONE_NUMBER_ID:
        return False, None, "WhatsApp credentials not configured"

    url = (
        f"{settings.WHATSAPP_API_BASE_URL.rstrip('/')}/"
        f"{settings.WHATSAPP_API_VERSION}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    )
    template: dict = {"name": template_name, "language": {"code": language}}
    if body_params:
        template["components"] = [
            {
                "type": "body",
                "parameters": [{"type": "text", "text": str(p)} for p in body_params],
            }
        ]
    payload = {
        "messaging_product": "whatsapp",
        # Cloud API wants the number without '+'
        "to": to.lstrip("+"),
        "type": "template",
        "template": template,
    }

    try:
        async with httpx.AsyncClient(timeout=settings.WHATSAPP_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                url,
                json=payload,
                headers={"Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}"},
            )
        data = resp.json() if resp.content else {}
        if resp.status_code >= 400:
            err = data.get("error", {}) if isinstance(data, dict) else {}
            return False, None, f"HTTP {resp.status_code}: {err.get('message') or resp.text[:500]}"
        messages = data.get("messages") or [{}]
        return True, messages[0].get("id"), None
    except Exception as exc:  # noqa: BLE001
        return False, None, f"{type(exc).__name__}: {exc}"


async def send_whatsapp_template(
    *,
    db: AsyncSession,
    to_phone: Optional[str],
    template_name: str,
    body_params: Optional[List[str]] = None,
    language: Optional[str] = None,
    category: str = "notification",
    user_id: Optional[_uuid.UUID] = None,
) -> bool:
    """Send a WhatsApp template message and log it in ``whatsapp_logs``.

    Returns True if Meta accepted the message. Never raises. When
    ``WHATSAPP_ENABLED`` is false nothing is sent or logged.
    """
    if not settings.WHATSAPP_ENABLED:
        logger.debug("whatsapp_disabled_skip", template=template_name, category=category)
        return False

    params = list(body_params or [])
    lang = language or settings.WHATSAPP_TEMPLATE_LANGUAGE
    to = normalize_phone(to_phone)

    if not to:
        success, message_id, error = False, None, f"Invalid phone number: {to_phone!r}"
    else:
        success, message_id, error = await _post_template(to, template_name, lang, params)

    try:
        now = datetime.now(timezone.utc)
        db.add(
            WhatsAppLog(
                user_id=user_id,
                to_phone=to or (to_phone or "")[:20],
                template_name=template_name,
                language=lang,
                body_params=params,
                status="sent" if success else "failed",
                sent_at=now if success else None,
                error_message=error,
                provider="meta_cloud",
                provider_message_id=message_id,
                audit_metadata={"category": category},
            )
        )
        await db.flush()
    except Exception as exc:  # noqa: BLE001
        logger.error("whatsapp_log_write_failed", error=str(exc))

    if success:
        logger.info("whatsapp_sent", to=to, template=template_name, category=category)
    else:
        logger.error("whatsapp_send_failed", to=to or to_phone, template=template_name, error=error)

    return success
