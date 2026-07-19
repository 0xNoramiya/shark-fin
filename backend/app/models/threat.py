"""Core threat-intelligence ORM models: Threat, Source, Alert."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.classifier.patterns import redact
from app.database import Base


def mask_sensitive(text: str) -> str:
    """Redact PII/financial data and truncate for safe storage and display.

    Delegates to the classifier's ``redact`` so there is one redaction rule set
    rather than two. This function previously carried its own weaker copy that
    understood only labelled secrets and bare card/NIK digits, which let
    unlabelled combolist records through intact — and because the preview is
    what STORE_RAW_CONTENT persists, that copy defeated the data-minimisation
    guarantee it was written to provide.

    Redaction runs before truncation: truncating first would leave a secret
    inside the first 200 characters untouched.
    """
    text = redact(text)
    return text[:200] + ('...' if len(text) > 200 else '')


# ── Enums ──


class SourceType(str, enum.Enum):
    """Origin of the collected intelligence."""
    TELEGRAM = "TELEGRAM"
    PASTE = "PASTE"
    GITHUB = "GITHUB"
    GOOGLE_DORK = "GOOGLE_DORK"


class Severity(str, enum.Enum):
    """Risk severity tier."""
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class ThreatStatus(str, enum.Enum):
    """Lifecycle status of a threat entry."""
    NEW = "NEW"
    VERIFIED = "VERIFIED"
    MITIGATED = "MITIGATED"
    FALSE_POSITIVE = "FALSE_POSITIVE"


# ── Models ──


class Source(Base):
    """A monitored intelligence source (channel, repo, paste site, etc.)."""

    __tablename__ = "sources"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    source_type: Mapped[SourceType] = mapped_column(
        Enum(SourceType, name="source_type_enum"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[str | None] = mapped_column(String(2048))
    enabled: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    threats: Mapped[list["Threat"]] = relationship(back_populates="source")


class Threat(Base):
    """A single detected threat / data-leak event."""

    __tablename__ = "threats"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )

    # Source linkage
    source_type: Mapped[SourceType] = mapped_column(
        Enum(SourceType, name="source_type_enum", create_type=False),
        nullable=False,
    )
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sources.id")
    )
    source_url: Mapped[str | None] = mapped_column(String(2048))

    # Payload
    raw_content: Mapped[str] = mapped_column(Text, nullable=False)
    content_preview: Mapped[str | None] = mapped_column(
        Text, nullable=True,
        comment="First 200 chars of content with PII masked",
    )
    detected_entities: Mapped[dict] = mapped_column(JSONB, default=dict)
    content_hash: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True,
        comment="SHA-256 of raw_content for dedup",
    )

    # Scoring & classification
    risk_score: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0,
        comment="0-100 composite risk score",
    )
    severity: Mapped[Severity] = mapped_column(
        Enum(Severity, name="severity_enum"), nullable=False, default=Severity.LOW
    )
    status: Mapped[ThreatStatus] = mapped_column(
        Enum(ThreatStatus, name="threat_status_enum"),
        nullable=False,
        default=ThreatStatus.NEW,
    )

    # Tagging
    institution_tags: Mapped[list[str] | None] = mapped_column(
        ARRAY(String(100)),
        comment="Financial institutions referenced (e.g. BRI, BCA)",
    )

    # Provenance
    source_metadata: Mapped[dict] = mapped_column(
        JSONB, default=dict,
        comment="Collector-supplied context (repo/path, channel, paste key)",
    )

    # Advisory LLM output. Deliberately kept out of risk_score/severity: those
    # stay deterministic and explainable, which is the property a regulator can
    # be asked to accept. Anything in here is a suggestion to an analyst and
    # carries the prompt version that produced it, so a past output can always
    # be traced to the instructions behind it.
    enrichment: Mapped[dict] = mapped_column(
        JSONB, default=dict,
        comment="Advisory model output (analyst brief, shape adjudication)",
    )
    needs_human_review: Mapped[bool] = mapped_column(
        default=False, nullable=False, index=True,
        comment=(
            "Set when a finding reached the queue on model judgement rather "
            "than a deterministic detection — an analyst must confirm it."
        ),
    )

    # Timestamps
    source_published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True,
        comment=(
            "Publication time at the source. NULL when the source exposes none "
            "(e.g. Google CSE), which is why MTTD is reported over non-NULL "
            "rows only: MTTD = created_at - source_published_at."
        ),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    source: Mapped[Source | None] = relationship(back_populates="threats")
    alerts: Mapped[list["Alert"]] = relationship(back_populates="threat")


class Alert(Base):
    """Webhook/notification record dispatched for a threat."""

    __tablename__ = "alerts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    threat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("threats.id"), nullable=False
    )
    channel: Mapped[str] = mapped_column(
        String(50), nullable=False, comment="webhook | email | sms"
    )
    destination: Mapped[str] = mapped_column(String(2048), nullable=False)
    payload: Mapped[dict] = mapped_column(JSONB, default=dict)
    sent_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    threat: Mapped[Threat] = relationship(back_populates="alerts")
