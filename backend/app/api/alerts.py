"""Webhook subscription management endpoints."""

from __future__ import annotations

import uuid
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crypto import SecretKeyMissing, encrypt
from app.database import get_session
from app.middleware.auth import require_api_key
from app.models.webhook import WebhookSubscription
from app.services.audit import record_audit

router = APIRouter(prefix="/alerts", tags=["alerts"])


# ── Schemas ──


class WebhookRegisterRequest(BaseModel):
    """Request body for webhook registration."""
    url: str
    institution: str
    min_severity: str = "HIGH"
    secret: str
    """Shared signing secret. SHARK-Fin stores it encrypted and uses it to HMAC
    each payload; it is never sent back over the wire."""


class WebhookResponse(BaseModel):
    """Webhook subscription response. The signing secret is never returned."""
    id: uuid.UUID
    url: str
    institution: str
    min_severity: str
    active: bool

    model_config = {"from_attributes": True}


class WebhookRegisterResponse(BaseModel):
    subscription_id: uuid.UUID
    message: str
    signature_header: str
    signature_scheme: str


# ── Endpoints ──


@router.post(
    "/webhook/register",
    response_model=WebhookRegisterResponse,
)
async def register_webhook(
    body: WebhookRegisterRequest,
    session: AsyncSession = Depends(get_session),
    api_key: str = Depends(require_api_key),
) -> dict:
    """Register a webhook endpoint for alert delivery. Recorded in the audit log."""
    try:
        ciphertext = encrypt(body.secret)
    except SecretKeyMissing as exc:
        # Refuse rather than fall back to plaintext storage.
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    sub = WebhookSubscription(
        url=body.url,
        institution=body.institution,
        min_severity=body.min_severity.upper(),
        secret_ciphertext=ciphertext,
    )
    session.add(sub)
    await session.commit()
    await session.refresh(sub)

    await record_audit(
        session,
        action="webhook.register",
        api_key=api_key,
        target_id=sub.id,
        detail={"institution": sub.institution, "min_severity": sub.min_severity},
    )

    return {
        "subscription_id": sub.id,
        "message": "Webhook terdaftar",
        "signature_header": "X-SHARK-Fin-Signature",
        "signature_scheme": (
            "sha256=HMAC_SHA256(secret, '<X-SHARK-Fin-Timestamp>.' + raw_body)"
        ),
    }


@router.get(
    "/webhook/subscriptions",
    response_model=List[WebhookResponse],
    dependencies=[Depends(require_api_key)],
)
async def list_webhooks(
    session: AsyncSession = Depends(get_session),
) -> list:
    """List all active webhook subscriptions."""
    stmt = select(WebhookSubscription).where(
        WebhookSubscription.active == True
    )
    result = await session.execute(stmt)
    return list(result.scalars().all())


@router.delete(
    "/webhook/{subscription_id}",
)
async def delete_webhook(
    subscription_id: uuid.UUID,
    session: AsyncSession = Depends(get_session),
    api_key: str = Depends(require_api_key),
) -> dict:
    """Deactivate a webhook subscription. Recorded in the audit log."""
    sub = await session.get(WebhookSubscription, subscription_id)
    if not sub:
        raise HTTPException(status_code=404, detail="Webhook not found")

    sub.active = False
    await session.commit()

    await record_audit(
        session,
        action="webhook.delete",
        api_key=api_key,
        target_id=subscription_id,
        detail={"institution": sub.institution},
    )
    return {"message": "Webhook dihapus", "id": str(subscription_id)}
