"""The classification path, shared by the live collectors and the demo seeder.

This exists so the seeder cannot drift from production behaviour. It previously
hand-wrote every ``risk_score``, ``severity`` and entity list as a literal and
never invoked the scanner or the scorer at all, so the demo dashboard displayed
a threat landscape the code itself would never produce: 13 of 20 rows carried a
severity the scorer disagreed with, and 4 contained nothing detectable, meaning
the real pipeline would have dropped them outright.

Anything that turns raw text into a scored finding belongs here, so that both
callers get it identically.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import List

from app.classifier.patterns import (
    EntityType,
    IndonesianFinancialEntity,
    PatternScanner,
    extract_claimed_volume,
)
from app.classifier.scorer import RiskScore, RiskScorer
from app.config import settings
from app.enrichment.adjudicator import adjudicate_text
from app.enrichment.brief import write_brief
from app.models.threat import Severity as ModelSeverity
from app.models.threat import mask_sensitive

scanner = PatternScanner()
scorer = RiskScorer()

# The scorer and the ORM each define their own Severity enum; they are bridged
# by value. Adding a tier to one without the other breaks this lookup.
_SEVERITY_MAP: dict[str, ModelSeverity] = {
    "LOW": ModelSeverity.LOW,
    "MEDIUM": ModelSeverity.MEDIUM,
    "HIGH": ModelSeverity.HIGH,
    "CRITICAL": ModelSeverity.CRITICAL,
}


@dataclass
class Classified:
    """Everything derived from one piece of raw content."""

    entities: List[IndonesianFinancialEntity]
    risk: RiskScore
    severity: ModelSeverity
    institution_tags: list[str] | None
    preview: str
    stored_raw: str
    entity_counts: dict[str, int]
    claimed_volume: int | None


def classify(
    content: str,
    *,
    posted_at: datetime | None = None,
    source_label: str = "paste",
) -> Classified | None:
    """Scan, score and mask *content*. Returns None if nothing was detected.

    A None return is how the pipeline drops noise: content with no recognisable
    financial entity never becomes a Threat.
    """
    entities = scanner.scan(content)
    if not entities:
        return None

    # Prefer the volume the post advertises over the number of entities matched.
    # A dump shows three sample cards and claims 240.000; counting entities
    # scores the largest leaks as though they were the smallest.
    claimed_volume = extract_claimed_volume(content)

    risk = scorer.score(
        entities,
        record_count=claimed_volume or len(entities),
        posted_at=posted_at,
        source_label=source_label,
    )

    institution_tags = list({
        e.matched_value.upper()
        for e in entities
        if e.pattern_type == EntityType.BANK_NAME
    }) or None

    preview = mask_sensitive(content)

    # UU PDP data minimisation: with STORE_RAW_CONTENT disabled the original
    # text is never persisted — only the masked preview survives storage. The
    # full text is still used in-memory for classification and dedup.
    stored_raw = content if settings.STORE_RAW_CONTENT else preview

    entity_counts: dict[str, int] = {}
    for e in entities:
        entity_counts[e.pattern_type.value] = (
            entity_counts.get(e.pattern_type.value, 0) + 1
        )

    return Classified(
        entities=entities,
        risk=risk,
        severity=_SEVERITY_MAP[risk.severity.value],
        institution_tags=institution_tags,
        preview=preview,
        stored_raw=stored_raw,
        entity_counts=entity_counts,
        claimed_volume=claimed_volume,
    )


# ── Advisory enrichment ─────────────────────────────────────────────────────
#
# Everything below is optional and runs *after* a score already exists. None of
# it can change ``risk_score`` or ``severity``: the deterministic verdict is the
# verdict. A model may add a note to it, or route something to a human — never
# decide it.

# Score given to a finding that reached the queue on model judgement alone.
# A constant rather than anything derived, because there is by definition no
# validated entity to derive from. It sits mid-scale so such findings sort
# above noise and below anything the scanner actually confirmed.
PROVISIONAL_SCORE = 40


async def enrich(
    classified: Classified, *, source_label: str = "paste"
) -> dict[str, object]:
    """Return advisory extras for an already-scored finding.

    Never raises: the enrichment client swallows its own failures and returns
    ``None``, so the worst outcome is an empty dict.
    """
    brief = await write_brief(
        classified.preview,
        entity_counts=classified.entity_counts,
        risk_score=classified.risk.score,
        factors=list(classified.risk.factors),
        source_label=source_label,
    )
    return {"brief": brief.as_dict()} if brief else {}


@dataclass
class Provisional:
    """A candidate surfaced by model judgement, pending human confirmation."""

    preview: str
    stored_raw: str
    risk_score: int
    severity: ModelSeverity
    enrichment: dict[str, object]
    needs_human_review: bool = True


async def adjudicate_undetected(content: str) -> Provisional | None:
    """Second chance for content the scanner found nothing in.

    A combolist of bare usernames (``rudi_h:pass123``) carries no email, no
    phone number and no checksum-verifiable number, so there is nothing for the
    scanner to anchor on and :func:`classify` correctly returns ``None``. That
    is a real gap, and it is the format Indonesian sellers use most.

    The adjudicator judges the *shape* of such a block — never its text — and
    when it is confident, the finding is queued for a human at a fixed
    provisional score. It is flagged, not confirmed: an analyst decides whether
    it is real, and that decision is what the audit trail records.
    """
    verdict = await adjudicate_text(content)
    if verdict is None:
        return None

    preview = mask_sensitive(content)
    return Provisional(
        preview=preview,
        stored_raw=content if settings.STORE_RAW_CONTENT else preview,
        risk_score=PROVISIONAL_SCORE,
        severity=ModelSeverity.MEDIUM,
        enrichment={"adjudication": verdict.as_dict()},
    )
