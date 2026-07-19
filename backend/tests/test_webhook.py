"""Tests for webhook subscription CRUD and severity-filtered dispatch.

Importing WebhookSubscription at module level registers the table on
Base.metadata so the conftest db_engine fixture creates it.
"""

from __future__ import annotations

import hashlib
import hmac
import json

import pytest
from httpx import AsyncClient

import app.services.webhook as webhook_service
from app.crypto import encrypt
from app.models.webhook import WebhookSubscription
from app.services.webhook import dispatch_webhooks

_KEY = {"X-API-Key": "sharkfin-demo-key-2026"}


# ── Fake httpx client so dispatch never touches the network ──


class _FakeResp:
    status_code = 200


class _FakeClient:
    """Records every POST and returns HTTP 200 without any real request."""

    calls: list[dict] = []

    def __init__(self, *args, **kwargs) -> None:
        pass

    async def __aenter__(self) -> "_FakeClient":
        return self

    async def __aexit__(self, *args) -> bool:
        return False

    async def post(self, url, content=None, json=None, headers=None):
        _FakeClient.calls.append(
            {"url": url, "content": content, "json": json, "headers": headers}
        )
        return _FakeResp()


@pytest.fixture(autouse=True)
def _patch_httpx(monkeypatch):
    _FakeClient.calls = []
    monkeypatch.setattr(webhook_service.httpx, "AsyncClient", _FakeClient)


def _sub(url: str, institution: str, min_severity: str, secret: str, **kw):
    return WebhookSubscription(
        url=url,
        institution=institution,
        min_severity=min_severity,
        secret_ciphertext=encrypt(secret),
        **kw,
    )


# ── CRUD endpoints ──


class TestWebhookCRUD:
    @pytest.mark.asyncio
    async def test_register_requires_auth(self, client: AsyncClient):
        resp = await client.post(
            "/api/v1/alerts/webhook/register",
            json={"url": "https://soc.bank.id/hook", "institution": "BRI",
                  "min_severity": "HIGH", "secret": "s3cret"},
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_register_list_delete(self, client: AsyncClient):
        reg = await client.post(
            "/api/v1/alerts/webhook/register",
            headers=_KEY,
            json={"url": "https://soc.bank.id/hook", "institution": "BRI",
                  "min_severity": "HIGH", "secret": "s3cret"},
        )
        assert reg.status_code == 200
        sub_id = reg.json()["subscription_id"]

        listed = await client.get("/api/v1/alerts/webhook/subscriptions", headers=_KEY)
        assert listed.status_code == 200
        assert any(s["id"] == sub_id for s in listed.json())

        deleted = await client.delete(f"/api/v1/alerts/webhook/{sub_id}", headers=_KEY)
        assert deleted.status_code == 200

        # Deactivated subscriptions disappear from the active list.
        listed_after = await client.get(
            "/api/v1/alerts/webhook/subscriptions", headers=_KEY
        )
        assert all(s["id"] != sub_id for s in listed_after.json())

    @pytest.mark.asyncio
    async def test_secret_is_never_returned(self, client: AsyncClient):
        await client.post(
            "/api/v1/alerts/webhook/register",
            headers=_KEY,
            json={"url": "https://soc.bank.id/hook", "institution": "BRI",
                  "min_severity": "HIGH", "secret": "s3cret-do-not-echo"},
        )
        listed = await client.get("/api/v1/alerts/webhook/subscriptions", headers=_KEY)
        assert "s3cret-do-not-echo" not in listed.text

    @pytest.mark.asyncio
    async def test_secret_is_encrypted_at_rest(self, client: AsyncClient, db_session):
        from sqlalchemy import select

        await client.post(
            "/api/v1/alerts/webhook/register",
            headers=_KEY,
            json={"url": "https://soc.bank.id/hook", "institution": "BRI",
                  "min_severity": "HIGH", "secret": "plaintext-would-be-bad"},
        )
        rows = (await db_session.execute(select(WebhookSubscription))).scalars().all()
        assert rows
        for row in rows:
            assert "plaintext-would-be-bad" not in row.secret_ciphertext


# ── Dispatch logic ──


class TestDispatch:
    @pytest.mark.asyncio
    async def test_no_subscribers_returns_zero(self, db_session):
        sent = await dispatch_webhooks({"threat_id": "x"}, "CRITICAL", db_session)
        assert sent == 0
        assert _FakeClient.calls == []

    @pytest.mark.asyncio
    async def test_severity_filter(self, db_session):
        # HIGH subscriber should get a CRITICAL alert; CRITICAL-only subscriber
        # should NOT get a MEDIUM alert.
        db_session.add_all([
            _sub("https://high.soc/hook", "BRI", "HIGH", "k1"),
            _sub("https://critical.soc/hook", "BCA", "CRITICAL", "k2"),
        ])
        await db_session.commit()

        sent = await dispatch_webhooks(
            {"threat_id": "abc", "severity": "MEDIUM"}, "MEDIUM", db_session
        )
        # Neither HIGH nor CRITICAL subscriber wants a MEDIUM alert.
        assert sent == 0

        _FakeClient.calls = []
        sent = await dispatch_webhooks(
            {"threat_id": "abc", "severity": "CRITICAL"}, "CRITICAL", db_session
        )
        # Both subscribers want CRITICAL.
        assert sent == 2
        assert {c["url"] for c in _FakeClient.calls} == {
            "https://high.soc/hook", "https://critical.soc/hook"
        }
        for c in _FakeClient.calls:
            assert json.loads(c["content"])["event"] == "threat.detected"

    @pytest.mark.asyncio
    async def test_inactive_subscriber_skipped(self, db_session):
        db_session.add(
            _sub("https://off.soc/hook", "BNI", "LOW", "k3", active=False)
        )
        await db_session.commit()

        sent = await dispatch_webhooks(
            {"threat_id": "abc"}, "CRITICAL", db_session
        )
        assert sent == 0


class TestDispatchSigning:
    """The secret authenticates the alert; it must never travel with it."""

    @pytest.mark.asyncio
    async def test_secret_is_not_transmitted(self, db_session):
        db_session.add(_sub("https://soc/hook", "BRI", "LOW", "super-secret-value"))
        await db_session.commit()

        await dispatch_webhooks({"threat_id": "abc"}, "CRITICAL", db_session)
        call = _FakeClient.calls[0]
        blob = json.dumps({"h": call["headers"]}) + (call["content"] or b"").decode()
        assert "super-secret-value" not in blob
        assert "X-SHARK-Fin-Key" not in call["headers"]

    @pytest.mark.asyncio
    async def test_signature_verifies_against_the_secret(self, db_session):
        secret = "shared-signing-secret"
        db_session.add(_sub("https://soc/hook", "BRI", "LOW", secret))
        await db_session.commit()

        await dispatch_webhooks({"threat_id": "abc"}, "CRITICAL", db_session)
        call = _FakeClient.calls[0]
        ts = call["headers"]["X-SHARK-Fin-Timestamp"]
        expected = hmac.new(
            secret.encode(), f"{ts}.".encode() + call["content"], hashlib.sha256
        ).hexdigest()
        assert call["headers"]["X-SHARK-Fin-Signature"] == f"sha256={expected}"

    @pytest.mark.asyncio
    async def test_signature_covers_the_body(self, db_session):
        """A signature over a fixed string would authenticate any payload."""
        secret = "shared-signing-secret"
        db_session.add(_sub("https://soc/hook", "BRI", "LOW", secret))
        await db_session.commit()

        await dispatch_webhooks({"threat_id": "abc"}, "CRITICAL", db_session)
        call = _FakeClient.calls[0]
        ts = call["headers"]["X-SHARK-Fin-Timestamp"]
        tampered = call["content"].replace(b"abc", b"xyz")
        forged = hmac.new(
            secret.encode(), f"{ts}.".encode() + tampered, hashlib.sha256
        ).hexdigest()
        assert call["headers"]["X-SHARK-Fin-Signature"] != f"sha256={forged}"

    @pytest.mark.asyncio
    async def test_unreadable_secret_skips_rather_than_sends_unsigned(
        self, db_session
    ):
        # Simulates a rotated encryption key: the row survives but is unusable.
        db_session.add(WebhookSubscription(
            url="https://soc/hook", institution="BRI", min_severity="LOW",
            secret_ciphertext="not-a-valid-fernet-token",
        ))
        await db_session.commit()

        sent = await dispatch_webhooks({"threat_id": "abc"}, "CRITICAL", db_session)
        assert sent == 0
        assert _FakeClient.calls == []
