"""Add advisory enrichment columns to threats

The LLM enrichment layer is advisory: it may annotate a finding or route one to
a human, and it may never alter ``risk_score`` or ``severity``. That separation
is expressed in the schema itself — the model's output lands in its own column
beside the deterministic verdict rather than inside it.

``needs_human_review`` is indexed because the review queue is a routine filter,
not an occasional report.

Revision ID: d3e4f5a6b7c8
Revises: c2d3e4f5a6b7
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "d3e4f5a6b7c8"
down_revision: Union[str, None] = "c2d3e4f5a6b7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "threats",
        sa.Column(
            "enrichment",
            postgresql.JSONB(astext_type=sa.Text()),
            # NOT NULL with an empty-object default, matching the model. A
            # nullable column would force every reader to distinguish "no
            # enrichment" from "enrichment layer was off", which is a
            # distinction nothing downstream actually needs.
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
            comment="Advisory model output (analyst brief, shape adjudication)",
        ),
    )
    op.add_column(
        "threats",
        sa.Column(
            "needs_human_review",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
            comment=(
                "Set when a finding reached the queue on model judgement "
                "rather than a deterministic detection — an analyst must "
                "confirm it."
            ),
        ),
    )
    op.create_index(
        "ix_threats_needs_human_review", "threats", ["needs_human_review"]
    )


def downgrade() -> None:
    op.drop_index("ix_threats_needs_human_review", table_name="threats")
    op.drop_column("threats", "needs_human_review")
    op.drop_column("threats", "enrichment")
