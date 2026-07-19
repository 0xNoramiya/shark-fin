"""Integration tests for the threats API.

Uses a real PostgreSQL database (from docker-compose) to verify
endpoint behaviour with actual data. Fixtures are in conftest.py.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.classifier.dedup import content_hash
from app.models.threat import Severity, SourceType, Threat, ThreatStatus


class TestListThreats:
    @pytest.mark.asyncio
    async def test_empty_list(self, client: AsyncClient):
        resp = await client.get("/api/v1/threats")
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["total"] == 0
        assert "limit" in data
        assert "offset" in data

    @pytest.mark.asyncio
    async def test_with_data(self, client: AsyncClient, sample_threat: Threat):
        resp = await client.get("/api/v1/threats")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 1
        item = data["items"][0]
        assert item["id"] == str(sample_threat.id)
        assert item["source_type"] == "TELEGRAM"
        assert item["severity"] == "HIGH"
        assert item["risk_score"] == 65

    @pytest.mark.asyncio
    async def test_filter_by_severity(
        self, client: AsyncClient, sample_threat: Threat
    ):
        resp = await client.get("/api/v1/threats?severity=HIGH")
        assert resp.json()["total"] == 1

        resp = await client.get("/api/v1/threats?severity=LOW")
        assert resp.json()["total"] == 0

    @pytest.mark.asyncio
    async def test_filter_by_source_type(
        self, client: AsyncClient, sample_threat: Threat
    ):
        resp = await client.get("/api/v1/threats?source_type=TELEGRAM")
        assert resp.json()["total"] == 1

        resp = await client.get("/api/v1/threats?source_type=PASTE")
        assert resp.json()["total"] == 0

    @pytest.mark.asyncio
    async def test_filter_by_institution(
        self, client: AsyncClient, sample_threat: Threat
    ):
        resp = await client.get("/api/v1/threats?institution=BRI")
        assert resp.json()["total"] == 1

        resp = await client.get("/api/v1/threats?institution=BCA")
        assert resp.json()["total"] == 0

    @pytest.mark.asyncio
    async def test_pagination(self, client: AsyncClient, sample_threat: Threat):
        resp = await client.get("/api/v1/threats?limit=1&offset=0")
        assert resp.json()["total"] == 1
        assert len(resp.json()["items"]) == 1

        resp = await client.get("/api/v1/threats?limit=1&offset=1")
        assert len(resp.json()["items"]) == 0


class TestGetThreat:
    @pytest.mark.asyncio
    async def test_found(self, client: AsyncClient, sample_threat: Threat):
        resp = await client.get(f"/api/v1/threats/{sample_threat.id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == str(sample_threat.id)
        assert "detected_entities" in data
        assert "content_preview" in data

    @pytest.mark.asyncio
    async def test_not_found(self, client: AsyncClient):
        fake_id = uuid.uuid4()
        resp = await client.get(f"/api/v1/threats/{fake_id}")
        assert resp.status_code == 404


class TestUpdateStatus:
    @pytest.mark.asyncio
    async def test_update_status(
        self, client: AsyncClient, sample_threat: Threat
    ):
        resp = await client.patch(
            f"/api/v1/threats/{sample_threat.id}/status",
            json={"status": "VERIFIED"},
            headers={"X-API-Key": "sharkfin-demo-key-2026"},
        )
        assert resp.status_code == 200
        assert resp.json()["status"] == "VERIFIED"

    @pytest.mark.asyncio
    async def test_update_unauthorized(self, client: AsyncClient, sample_threat: Threat):
        resp = await client.patch(
            f"/api/v1/threats/{sample_threat.id}/status",
            json={"status": "VERIFIED"},
        )
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_update_not_found(self, client: AsyncClient):
        fake_id = uuid.uuid4()
        resp = await client.patch(
            f"/api/v1/threats/{fake_id}/status",
            json={"status": "VERIFIED"},
            headers={"X-API-Key": "sharkfin-demo-key-2026"},
        )
        assert resp.status_code == 404


class TestStatsSummary:
    @pytest.mark.asyncio
    async def test_empty_stats(self, client: AsyncClient):
        resp = await client.get("/api/v1/stats/summary")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_threats"] == 0
        assert "by_severity" in data
        assert "by_source" in data
        assert "institutions_mentioned" in data

    @pytest.mark.asyncio
    async def test_stats_with_data(
        self, client: AsyncClient, sample_threat: Threat
    ):
        resp = await client.get("/api/v1/stats/summary")
        data = resp.json()
        assert data["total_threats"] == 1
        assert data["by_severity"]["HIGH"] == 1
        assert data["by_source"]["TELEGRAM"] == 1
        assert "BRI" in data["institutions_mentioned"]

    @pytest.mark.asyncio
    async def test_summary_shape_is_stable(
        self, client: AsyncClient, sample_threat: Threat
    ):
        """Pin the response contract — the frontend reads these keys by name."""
        data = (await client.get("/api/v1/stats/summary")).json()
        for field in (
            "total_threats", "by_severity", "by_source", "by_status",
            "total_entities_detected", "institutions_mentioned", "mttd",
        ):
            assert field in data, f"Missing field: {field}"
        for field in (
            "measurable_threats", "unmeasurable_threats",
            "median_hours", "p95_hours",
        ):
            assert field in data["mttd"], f"Missing mttd field: {field}"

    @pytest.mark.asyncio
    async def test_entities_detected_sums_scanner_output(
        self, client: AsyncClient, sample_threat: Threat
    ):
        """The sample threat carries one entity — not `total_threats * 5`."""
        data = (await client.get("/api/v1/stats/summary")).json()
        assert data["total_entities_detected"] == 1


class TestMttd:
    """MTTD is only defined where the source exposed a publication time."""

    @pytest.mark.asyncio
    async def test_unmeasurable_when_no_publication_time(
        self, client: AsyncClient, sample_threat: Threat
    ):
        data = (await client.get("/api/v1/stats/summary")).json()
        assert data["mttd"]["measurable_threats"] == 0
        assert data["mttd"]["unmeasurable_threats"] == 1
        assert data["mttd"]["median_hours"] is None

    @pytest.mark.asyncio
    async def test_measured_from_publication_to_detection(
        self, client: AsyncClient, db_session: AsyncSession
    ):
        raw = "Bocoran NIK 3201234567890123 rekening BCA"
        published = datetime.now(timezone.utc) - timedelta(hours=6)
        db_session.add(
            Threat(
                source_type=SourceType.PASTE,
                source_url="https://pastebin.com/abc123",
                raw_content=raw,
                content_hash=content_hash(raw),
                risk_score=55,
                severity=Severity.MEDIUM,
                status=ThreatStatus.NEW,
                source_published_at=published,
                detected_entities={"entities": [], "count": 2},
            )
        )
        await db_session.commit()

        data = (await client.get("/api/v1/stats/summary")).json()
        assert data["mttd"]["measurable_threats"] == 1
        assert data["mttd"]["unmeasurable_threats"] == 0
        # created_at is server-side now(), so the gap is the 6h we backdated.
        assert 5.9 < data["mttd"]["median_hours"] < 6.1


class TestResponseShape:
    @pytest.mark.asyncio
    async def test_threat_response_has_all_fields(
        self, client: AsyncClient, sample_threat: Threat
    ):
        resp = await client.get("/api/v1/threats")
        item = resp.json()["items"][0]
        required_fields = [
            "id", "source_type", "source_url", "content_preview",
            "detected_entities", "content_hash", "risk_score",
            "severity", "status", "institution_tags",
            "created_at", "updated_at",
        ]
        for field in required_fields:
            assert field in item, f"Missing field: {field}"
