"""Tests for the collect -> classify -> score -> persist -> alert spine.

This chain is the product, and it had no tests at all: 103 tests covered the
patterns, scorer, API, webhooks and audit trail, but nothing exercised
``scheduler._process_intel``, which is the function that actually turns
collected text into a stored Threat.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

import app.scheduler as scheduler_mod
import app.services.webhook as webhook_service
from app.config import settings
from app.crypto import encrypt
from app.models.threat import Severity, SourceType, Threat
from app.models.webhook import WebhookSubscription
from app.scheduler import _process_intel

COMBOLIST = (
    "=== COMBOLIST BANKING INDONESIA 2026 ===\n"
    "12.450 akun internet banking verified\n"
    "user1@gmail.com|BcaKu2026!|BCA|2026-03-15\n"
)
NO_ENTITIES = "Selamat pagi, ini catatan rapat mingguan tim produk.\n"


class _FakeResp:
    status_code = 200


class _FakeClient:
    calls: list[dict] = []

    def __init__(self, *a, **kw) -> None:
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def post(self, url, content=None, json=None, headers=None):
        _FakeClient.calls.append({"url": url, "content": content, "headers": headers})
        return _FakeResp()


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    _FakeClient.calls = []
    monkeypatch.setattr(webhook_service.httpx, "AsyncClient", _FakeClient)


@pytest.fixture(autouse=True)
def _bind_to_test_db(db_engine, monkeypatch):
    """Point the pipeline's session factory at the per-test engine.

    Unlike the API (which takes a session via a FastAPI dependency the tests can
    override), ``_process_intel`` opens its own session from the app's global
    factory. That factory's engine is built at import time and pools connections
    on whatever event loop was current then, while every test runs on a fresh
    loop — so the pooled connection belongs to a dead one.
    """
    factory = async_sessionmaker(
        db_engine, class_=AsyncSession, expire_on_commit=False
    )
    monkeypatch.setattr(scheduler_mod, "async_session", factory)


@pytest.fixture(autouse=True)
def _no_redis(monkeypatch):
    """Redis is an optional accelerator; the DB is authoritative.

    Stubbing it keeps these tests about the pipeline rather than the cache, and
    lets them run without a Redis instance.
    """
    import app.cache as cache

    async def _never_seen(_h):
        return False

    async def _noop(_h):
        return None

    monkeypatch.setattr(cache, "seen_recently", _never_seen)
    monkeypatch.setattr(cache, "remember", _noop)


async def _threats(session) -> list[Threat]:
    return list((await session.execute(select(Threat))).scalars().all())


class TestProcessIntelPersists:
    @pytest.mark.asyncio
    async def test_stores_a_scored_threat(self, db_engine, db_session):
        await _process_intel(
            "PASTE", "https://pastebin.com/abc", COMBOLIST, None, {}
        )
        rows = await _threats(db_session)
        assert len(rows) == 1
        assert rows[0].risk_score > 0
        assert rows[0].source_type == SourceType.PASTE

    @pytest.mark.asyncio
    async def test_severity_is_consistent_with_the_score(
        self, db_engine, db_session
    ):
        await _process_intel(
            "PASTE", "https://pastebin.com/abc", COMBOLIST, None, {}
        )
        rows = await _threats(db_session)
        # The stored severity must be the scorer's own mapping of the stored
        # score, not an independently chosen label.
        assert rows[0].risk_score >= 61
        assert rows[0].severity == Severity.HIGH

    @pytest.mark.asyncio
    async def test_claimed_volume_raises_the_score_through_the_pipeline(
        self, db_engine, db_session
    ):
        """The advertised size must reach the scorer, not just the entity count.

        Both items hold one credential; only the volume claim differs. Scoring
        on entities alone would rate them identically.
        """
        small = "Bocoran akun BCA\nuser1@gmail.com|BcaKu2026!|BCA\n"
        large = "Bocoran 240.000 akun BCA\nuser1@gmail.com|BcaKu2026!|BCA\n"
        await _process_intel("PASTE", "https://pastebin.com/s", small, None, {})
        await _process_intel("PASTE", "https://pastebin.com/l", large, None, {})

        rows = {t.source_url: t for t in await _threats(db_session)}
        assert (
            rows["https://pastebin.com/l"].risk_score
            > rows["https://pastebin.com/s"].risk_score
        )

    @pytest.mark.asyncio
    async def test_content_with_no_entity_is_dropped(self, db_engine, db_session):
        await _process_intel(
            "PASTE", "https://pastebin.com/xyz", NO_ENTITIES, None, {}
        )
        assert await _threats(db_session) == []

    @pytest.mark.asyncio
    async def test_collector_metadata_is_persisted(self, db_engine, db_session):
        # This was accepted as an argument and silently discarded.
        meta = {"repo": "acme/leak", "path": ".env", "query": "npwp"}
        await _process_intel(
            "GITHUB", "https://github.com/acme/leak", COMBOLIST, None, meta
        )
        rows = await _threats(db_session)
        assert rows[0].source_metadata == meta

    @pytest.mark.asyncio
    async def test_publication_time_is_persisted_for_mttd(
        self, db_engine, db_session
    ):
        published = datetime.now(timezone.utc) - timedelta(hours=5)
        await _process_intel(
            "PASTE", "https://pastebin.com/abc", COMBOLIST, published, {}
        )
        rows = await _threats(db_session)
        assert rows[0].source_published_at is not None
        gap = rows[0].created_at - rows[0].source_published_at
        assert 4.9 < gap.total_seconds() / 3600 < 5.1

    @pytest.mark.asyncio
    async def test_unknown_publication_time_stays_null(self, db_engine, db_session):
        # Never defaulted to "now": that would report a measured MTTD of zero.
        await _process_intel(
            "GOOGLE_DORK", "https://example.com/x", COMBOLIST, None, {}
        )
        rows = await _threats(db_session)
        assert rows[0].source_published_at is None


class TestProcessIntelDedup:
    @pytest.mark.asyncio
    async def test_identical_content_is_stored_once(self, db_engine, db_session):
        for _ in range(3):
            await _process_intel(
                "PASTE", "https://pastebin.com/abc", COMBOLIST, None, {}
            )
        assert len(await _threats(db_session)) == 1

    @pytest.mark.asyncio
    async def test_same_content_from_a_different_url_is_still_a_duplicate(
        self, db_engine, db_session
    ):
        # Dedup keys on content, not location — reposts are the norm.
        await _process_intel("PASTE", "https://pastebin.com/a", COMBOLIST, None, {})
        await _process_intel("TELEGRAM", "https://t.me/x/1", COMBOLIST, None, {})
        assert len(await _threats(db_session)) == 1


class TestProcessIntelDataProtection:
    @pytest.mark.asyncio
    async def test_raw_content_is_not_persisted_by_default(
        self, db_engine, db_session
    ):
        assert settings.STORE_RAW_CONTENT is False
        await _process_intel(
            "PASTE", "https://pastebin.com/abc", COMBOLIST, None, {}
        )
        rows = await _threats(db_session)
        assert "BcaKu2026!" not in rows[0].raw_content
        assert "user1@gmail.com" not in rows[0].raw_content

    @pytest.mark.asyncio
    async def test_preview_is_redacted(self, db_engine, db_session):
        await _process_intel(
            "PASTE", "https://pastebin.com/abc", COMBOLIST, None, {}
        )
        rows = await _threats(db_session)
        assert "BcaKu2026!" not in rows[0].content_preview

    @pytest.mark.asyncio
    async def test_stored_entities_carry_no_raw_secret(self, db_engine, db_session):
        await _process_intel(
            "PASTE", "https://pastebin.com/abc", COMBOLIST, None, {}
        )
        rows = await _threats(db_session)
        blob = str(rows[0].detected_entities)
        assert "BcaKu2026!" not in blob
        assert "user1@gmail.com" not in blob

    @pytest.mark.asyncio
    async def test_raw_content_is_persisted_when_explicitly_enabled(
        self, db_engine, db_session, monkeypatch
    ):
        monkeypatch.setattr(settings, "STORE_RAW_CONTENT", True)
        await _process_intel(
            "PASTE", "https://pastebin.com/abc", COMBOLIST, None, {}
        )
        rows = await _threats(db_session)
        assert "BcaKu2026!" in rows[0].raw_content


class TestProcessIntelAlerting:
    @pytest.mark.asyncio
    async def test_matching_subscriber_is_alerted(self, db_engine, db_session):
        db_session.add(WebhookSubscription(
            url="https://soc.bri.co.id/hook", institution="BRI",
            min_severity="HIGH", secret_ciphertext=encrypt("s"),
        ))
        await db_session.commit()

        await _process_intel(
            "PASTE", "https://pastebin.com/abc", COMBOLIST, None, {}
        )
        assert len(_FakeClient.calls) == 1

    @pytest.mark.asyncio
    async def test_alert_payload_carries_no_raw_secret(self, db_engine, db_session):
        db_session.add(WebhookSubscription(
            url="https://soc.bri.co.id/hook", institution="BRI",
            min_severity="LOW", secret_ciphertext=encrypt("s"),
        ))
        await db_session.commit()

        await _process_intel(
            "PASTE", "https://pastebin.com/abc", COMBOLIST, None, {}
        )
        body = _FakeClient.calls[0]["content"].decode()
        assert "BcaKu2026!" not in body
        assert "user1@gmail.com" not in body

    @pytest.mark.asyncio
    async def test_a_failing_webhook_never_loses_the_threat(
        self, db_engine, db_session, monkeypatch
    ):
        """Alerting is best-effort; collection is not."""
        async def _explode(*a, **kw):
            raise RuntimeError("subscriber is down")

        monkeypatch.setattr(webhook_service, "dispatch_webhooks", _explode)
        import app.scheduler as scheduler_mod
        monkeypatch.setattr(scheduler_mod, "dispatch_webhooks", _explode)

        await _process_intel(
            "PASTE", "https://pastebin.com/abc", COMBOLIST, None, {}
        )
        assert len(await _threats(db_session)) == 1
