"""Second-stage judgement on credential-dump candidates the regexes cannot anchor.

Input is a :class:`~app.enrichment.shapes.ShapeReport`, never text. Output is
advisory: a verdict plus a confidence, recorded on the threat and shown to the
analyst as something to check. It cannot raise a risk score and it cannot mark
anything as confirmed on its own.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from app.config import settings
from app.enrichment.client import PROMPT_VERSION, LLMClient, client as default_client
from app.enrichment.shapes import ShapeReport, profile_candidates

logger = logging.getLogger(__name__)

SYSTEM = """You are assisting an Indonesian financial threat-intelligence system.

You will be given a STRUCTURAL PROFILE of a block of text. You will never see \
the text itself. Your task is to judge whether the structure is consistent with \
a leaked credential dump (a "combolist": many lines of username:password or \
account:pin pairs) rather than ordinary text that merely contains colons, such \
as prose, logs, configuration files, timestamps, or a table of contents.

Signals that suggest a dump: many lines repeating one narrow shape; right-hand \
tokens of password-like length (6-20) mixing character classes; left-hand \
tokens of username-like length; marketing or trading vocabulary nearby.

Signals that suggest otherwise: few lines; highly varied shapes; right-hand \
tokens that are uniformly short, uniformly numeric, or very long; no relevant \
vocabulary nearby.

Be conservative. A false positive sends an analyst to inspect a leak that does \
not exist and erodes their trust in every other finding. When the profile is \
ambiguous, say so with a low confidence rather than guessing.

Reply with a JSON object only, no prose:
{"is_credential_dump": bool, "confidence": float 0.0-1.0, "reasoning_id": \
"one short phrase in Bahasa Indonesia explaining the deciding signal"}"""


@dataclass
class Adjudication:
    """An advisory verdict about a candidate block."""

    is_credential_dump: bool
    confidence: float
    reason: str
    model_assisted: bool = True
    prompt_version: str = PROMPT_VERSION

    def as_dict(self) -> dict[str, object]:
        return {
            "is_credential_dump": self.is_credential_dump,
            "confidence": round(self.confidence, 3),
            "reason": self.reason,
            "model_assisted": self.model_assisted,
            "prompt_version": self.prompt_version,
        }


async def adjudicate(
    report: ShapeReport, *, llm: LLMClient | None = None
) -> Adjudication | None:
    """Judge *report*. Returns ``None`` when the layer is off or unsure."""
    llm = llm or default_client
    if not settings.LLM_SHAPE_ADJUDICATION or not llm.enabled:
        return None

    import json

    payload = await llm.complete_json(
        system=SYSTEM,
        prompt=json.dumps(report.as_prompt_payload(), ensure_ascii=False),
        max_tokens=256,
        fast=True,
    )
    if not payload:
        return None

    try:
        verdict = bool(payload["is_credential_dump"])
        confidence = float(payload["confidence"])
    except (KeyError, TypeError, ValueError):
        logger.warning("Adjudicator returned an unusable verdict: %r", payload)
        return None

    if not 0.0 <= confidence <= 1.0:
        logger.warning("Adjudicator returned out-of-range confidence: %r", confidence)
        return None

    if not verdict or confidence < settings.LLM_ADJUDICATION_THRESHOLD:
        return None

    reason = str(payload.get("reasoning_id", "")).strip()[:160] or "tanpa alasan"
    return Adjudication(
        is_credential_dump=True, confidence=confidence, reason=reason
    )


async def adjudicate_text(
    text: str, *, llm: LLMClient | None = None
) -> Adjudication | None:
    """Profile *text* locally, then adjudicate the profile.

    The profiling step is deterministic and runs regardless, so content with no
    dump-like structure never reaches the model at all.
    """
    report = profile_candidates(text)
    if report is None:
        return None
    return await adjudicate(report, llm=llm)
