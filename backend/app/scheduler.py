"""APScheduler-based job scheduler for periodic collection runs.

Orchestrates collectors → classifier → scorer → dedup → DB persistence.
"""

from __future__ import annotations

import logging
from datetime import datetime

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import select

from app.classifier.dedup import content_hash
from app import cache
from app.database import async_session
from app.models.threat import SourceType, Threat
from app.pipeline import adjudicate_undetected, classify, enrich
from app.services.webhook import dispatch_webhooks

logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()

# Map collector source_type strings to ORM enum
_SOURCE_MAP: dict[str, SourceType] = {
    "TELEGRAM": SourceType.TELEGRAM,
    "PASTE": SourceType.PASTE,
    "GITHUB": SourceType.GITHUB,
    "GOOGLE_DORK": SourceType.GOOGLE_DORK,
}


async def _process_provisional(
    session,
    source_type_str: str,
    source_url: str,
    content: str,
    h: str,
    posted_at: datetime | None,
    metadata: dict,
) -> None:
    """Persist a model-flagged candidate for human confirmation.

    No webhook is dispatched. Waking a SOC at 3am on a model's guess is how a
    tool teaches its users to ignore it, so provisional findings wait in the
    dashboard for an analyst instead of pushing themselves at one.
    """
    provisional = await adjudicate_undetected(content)
    if provisional is None:
        return

    threat = Threat(
        source_type=_SOURCE_MAP.get(source_type_str, SourceType.PASTE),
        source_url=source_url,
        raw_content=provisional.stored_raw,
        content_preview=provisional.preview,
        # No entities: the scanner genuinely found none, and claiming otherwise
        # would put an unverified count in front of an analyst.
        detected_entities={"entities": [], "count": 0},
        content_hash=h,
        risk_score=provisional.risk_score,
        severity=provisional.severity,
        institution_tags=None,
        source_metadata=metadata or {},
        source_published_at=posted_at,
        enrichment=provisional.enrichment,
        needs_human_review=True,
    )
    session.add(threat)
    await session.commit()
    await cache.remember(h)
    logger.info("Queued provisional finding for review from %s", source_url)


async def _process_intel(
    source_type_str: str,
    source_url: str,
    content: str,
    posted_at: datetime | None,
    metadata: dict,
) -> None:
    """Classify, score, deduplicate, and persist a single intel item."""
    # Dedup check — Redis fast-path first (shared across workers), DB authoritative.
    h = content_hash(content)
    if await cache.seen_recently(h):
        return

    async with async_session() as session:
        exists = await session.scalar(
            select(Threat.id).where(Threat.content_hash == h)
        )
        if exists:
            await cache.remember(h)
            return

        result = classify(
            content,
            posted_at=posted_at,
            source_label=source_type_str.lower(),
        )
        if result is None:
            # Nothing the scanner can anchor on. Before dropping it, let the
            # adjudicator look at the block's *shape* — bare-username
            # combolists are a real leak format with no verifiable entity in
            # them. Anything it surfaces is flagged for human confirmation and
            # never treated as detected.
            await _process_provisional(
                session, source_type_str, source_url, content, h, posted_at, metadata
            )
            return

        enrichment = await enrich(result, source_label=source_type_str.lower())

        threat = Threat(
            source_type=_SOURCE_MAP.get(source_type_str, SourceType.PASTE),
            source_url=source_url,
            raw_content=result.stored_raw,
            content_preview=result.preview,
            detected_entities={
                "entities": [e.to_dict() for e in result.entities],
                "count": len(result.entities),
            },
            content_hash=h,
            risk_score=result.risk.score,
            severity=result.severity,
            institution_tags=result.institution_tags,
            source_metadata=metadata or {},
            source_published_at=posted_at,
            enrichment=enrichment,
        )
        session.add(threat)
        await session.commit()
        await cache.remember(h)
        logger.info(
            "Saved threat score=%d severity=%s from %s",
            result.risk.score, result.risk.severity.value, source_url,
        )

        # Fire alerts to matching webhook subscribers. Best-effort: a webhook
        # failure must never break the collection pipeline.
        try:
            await dispatch_webhooks(
                {
                    "threat_id": str(threat.id),
                    "severity": result.risk.severity.value,
                    "risk_score": result.risk.score,
                    "source_type": threat.source_type.value,
                    "source_url": source_url,
                    "institution_tags": result.institution_tags,
                    "content_preview": result.preview,
                    "entity_counts": result.entity_counts,
                },
                result.risk.severity.value,
                session,
            )
        except Exception:
            logger.exception("Webhook dispatch failed for %s", source_url)


async def run_telegram_collector() -> None:
    """Execute the Telegram collector pipeline."""
    from app.collectors.telegram import TelegramCollector

    collector = TelegramCollector()
    try:
        async for intel in collector.collect():
            await _process_intel(
                intel.source_type,
                intel.source_url,
                intel.content,
                intel.posted_at,
                intel.metadata,
            )
    except Exception:
        logger.exception("Telegram collector failed")
    finally:
        await collector.disconnect()


async def run_paste_collector() -> None:
    """Execute the paste site collector pipeline."""
    from app.collectors.pastesite import PasteSiteCollector

    collector = PasteSiteCollector()
    try:
        async for intel in collector.collect():
            await _process_intel(
                intel.source_type,
                intel.source_url,
                intel.content,
                intel.posted_at,
                intel.metadata,
            )
    except Exception:
        logger.exception("Paste site collector failed")


async def run_github_collector() -> None:
    """Execute the GitHub collector pipeline."""
    from app.collectors.github import GitHubCollector

    collector = GitHubCollector()
    try:
        async for intel in collector.collect():
            await _process_intel(
                intel.source_type,
                intel.source_url,
                intel.content,
                intel.posted_at,
                intel.metadata,
            )
    except Exception:
        logger.exception("GitHub collector failed")


async def run_google_dork_collector() -> None:
    """Execute the Google Dork collector pipeline."""
    from app.collectors.google_dork import GoogleDorkCollector

    collector = GoogleDorkCollector()
    try:
        async for intel in collector.collect():
            await _process_intel(
                intel.source_type,
                intel.source_url,
                intel.content,
                intel.posted_at,
                intel.metadata,
            )
    except Exception:
        logger.exception("Google Dork collector failed")


def start_scheduler() -> None:
    """Register jobs and start the scheduler."""
    from app.config import settings

    scheduler.add_job(
        run_telegram_collector, "interval", minutes=5, id="telegram_collect",
    )
    scheduler.add_job(
        run_paste_collector, "interval", minutes=15, id="paste_collect",
    )
    scheduler.add_job(
        run_github_collector, "interval",
        seconds=settings.GITHUB_POLL_INTERVAL, id="github_collect",
    )
    scheduler.add_job(
        run_google_dork_collector, "interval",
        seconds=settings.GOOGLE_DORK_INTERVAL, id="google_dork_collect",
    )
    scheduler.start()
    logger.info(
        "Scheduler started: telegram (5m), paste (15m), github (%ds), google_dork (%ds)",
        settings.GITHUB_POLL_INTERVAL, settings.GOOGLE_DORK_INTERVAL,
    )


def stop_scheduler() -> None:
    """Gracefully shut down the scheduler."""
    scheduler.shutdown(wait=False)
