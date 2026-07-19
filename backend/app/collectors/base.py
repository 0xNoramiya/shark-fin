"""Abstract base class for all intelligence collectors."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import AsyncIterator

logger = logging.getLogger(__name__)


@dataclass
class RawIntel:
    """A single piece of raw intelligence from a source."""

    source_url: str
    content: str
    source_type: str = ""
    posted_at: datetime | None = None
    """When the content was published at the source, UTC.

    ``None`` means the source does not expose a publication time. It must never
    be defaulted to collection time: the scorer treats a recent ``posted_at`` as
    a freshness signal (x1.3 under 1h) and reports it as a risk factor, so a
    collection-time default would inflate every score and show the analyst a
    justification that is not true. ``None`` correctly yields a x1.0 multiplier
    and no factor. It also keeps MTTD honest — it is only measurable against a
    real publication time.
    """
    metadata: dict = field(default_factory=dict)


class BaseCollector(ABC):
    """Every collector must implement ``collect``."""

    @abstractmethod
    async def collect(self) -> AsyncIterator[RawIntel]:
        """Yield raw intelligence items from the source."""
        ...  # pragma: no cover
