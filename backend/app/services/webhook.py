"""Webhook dispatch service — fire-and-forget alert delivery."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crypto import decrypt
from app.models.webhook import WebhookSubscription

logger = logging.getLogger(__name__)

_SEVERITY_ORDER = {"LOW": 0, "MEDIUM": 1, "HIGH": 2, "CRITICAL": 3}


def sign_payload(secret: str, timestamp: str, body: bytes) -> str:
    """Return the HMAC-SHA256 signature for an outgoing payload.

    The timestamp is inside the signed material so a captured request cannot be
    replayed later against the same signature.
    """
    mac = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256)
    return f"sha256={mac.hexdigest()}"


async def dispatch_webhooks(
    threat_data: dict[str, Any],
    severity: str,
    db: AsyncSession,
) -> int:
    """Send threat alert to all matching webhook subscribers.

    Returns the number of successfully dispatched webhooks.
    """
    threat_level = _SEVERITY_ORDER.get(severity, 0)

    stmt = select(WebhookSubscription).where(WebhookSubscription.active == True)
    result = await db.execute(stmt)
    subs = list(result.scalars().all())

    if not subs:
        return 0

    dispatched = 0
    async with httpx.AsyncClient(timeout=10.0) as client:
        for sub in subs:
            sub_level = _SEVERITY_ORDER.get(sub.min_severity, 0)
            if sub_level > threat_level:
                continue

            secret = decrypt(sub.secret_ciphertext)
            if secret is None:
                # Unreadable secret (most likely a rotated encryption key).
                # Skip rather than dispatch unsigned: an unauthenticated alert
                # is worse than a missed one, because the subscriber cannot
                # tell it apart from an attacker's.
                logger.error(
                    "Cannot decrypt signing secret for %s — skipping dispatch. "
                    "Subscriber must re-register.", sub.url,
                )
                continue

            payload = {"event": "threat.detected", **threat_data}
            body = json.dumps(payload, separators=(",", ":")).encode()
            timestamp = str(int(time.time()))

            try:
                resp = await client.post(
                    sub.url,
                    content=body,
                    headers={
                        "Content-Type": "application/json",
                        # The secret itself is never sent. It used to travel in
                        # an X-SHARK-Fin-Key header on every single dispatch,
                        # which handed the shared secret to anything that could
                        # log or intercept the request.
                        "X-SHARK-Fin-Timestamp": timestamp,
                        "X-SHARK-Fin-Signature": sign_payload(
                            secret, timestamp, body
                        ),
                    },
                )
                if resp.status_code < 400:
                    dispatched += 1
                else:
                    logger.warning(
                        "Webhook %s returned %d", sub.url, resp.status_code
                    )
            except Exception as exc:
                logger.warning("Webhook dispatch failed for %s: %s", sub.url, exc)

    return dispatched
