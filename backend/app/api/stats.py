"""Statistics / dashboard summary endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import Float, Integer, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.models.threat import Severity, SourceType, Threat, ThreatStatus

router = APIRouter(prefix="/stats", tags=["stats"])


class MttdStats(BaseModel):
    """Mean-time-to-detect, measured against real source publication times."""

    measurable_threats: int
    """Findings whose source exposes a publication time — the MTTD denominator."""

    unmeasurable_threats: int
    """Findings from sources with no publication time (e.g. Google Custom
    Search). Excluded from MTTD rather than counted as zero delay."""

    median_hours: float | None
    p95_hours: float | None


class SummaryResponse(BaseModel):
    """Dashboard summary statistics."""

    total_threats: int
    by_severity: dict[str, int]
    by_source: dict[str, int]
    by_status: dict[str, int]
    total_entities_detected: int
    institutions_mentioned: list[str]
    mttd: MttdStats


def _counts_by(rows, enum_cls) -> dict[str, int]:
    """Fold grouped (enum, count) rows into a dict with every member present."""
    counts = {member.value: 0 for member in enum_cls}
    for value, count in rows:
        key = value.value if hasattr(value, "value") else str(value)
        counts[key] = count
    return counts


@router.get("/summary", response_model=SummaryResponse)
async def summary(session: AsyncSession = Depends(get_session)) -> dict:
    """Return aggregate threat stats for the dashboard."""
    total = await session.scalar(select(func.count(Threat.id))) or 0

    severity_rows = await session.execute(
        select(Threat.severity, func.count(Threat.id)).group_by(Threat.severity)
    )
    source_rows = await session.execute(
        select(Threat.source_type, func.count(Threat.id)).group_by(Threat.source_type)
    )
    status_rows = await session.execute(
        select(Threat.status, func.count(Threat.id)).group_by(Threat.status)
    )

    # Sum of entities the scanner actually detected. This replaces a hardcoded
    # `total * 5` guess that was presented to analysts as an exposure estimate.
    entities_detected = await session.scalar(
        select(
            func.coalesce(
                func.sum(cast(Threat.detected_entities["count"].astext, Integer)), 0
            )
        )
    ) or 0

    # MTTD is only defined where the source told us when the content was
    # published. Sources that expose no timestamp are reported separately
    # instead of being folded in as zero-delay detections.
    age_seconds = func.extract(
        "epoch", Threat.created_at - Threat.source_published_at
    )
    mttd_row = (
        await session.execute(
            select(
                func.count(Threat.id),
                func.percentile_cont(0.5).within_group(age_seconds),
                func.percentile_cont(0.95).within_group(age_seconds),
            ).where(Threat.source_published_at.isnot(None))
        )
    ).one()
    measurable, median_s, p95_s = mttd_row

    result = await session.execute(
        select(func.unnest(Threat.institution_tags))
        .where(Threat.institution_tags.isnot(None))
        .distinct()
    )
    institutions = [row[0] for row in result.all()]

    return {
        "total_threats": total,
        "by_severity": _counts_by(severity_rows, Severity),
        "by_source": _counts_by(source_rows, SourceType),
        "by_status": _counts_by(status_rows, ThreatStatus),
        "total_entities_detected": entities_detected,
        "institutions_mentioned": sorted(institutions),
        "mttd": {
            "measurable_threats": measurable or 0,
            "unmeasurable_threats": total - (measurable or 0),
            "median_hours": round(median_s / 3600, 2) if median_s is not None else None,
            "p95_hours": round(p95_s / 3600, 2) if p95_s is not None else None,
        },
    }
