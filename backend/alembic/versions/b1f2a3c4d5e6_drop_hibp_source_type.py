"""Drop the HIBP source type

HIBP was reachable from the enum, the config, the report labels and the UI, but
no collector ever existed to produce it — Stage-2 scope explicitly excluded it.
A source type that cannot produce data advertises a capability the system does
not have, so it is removed rather than left as an implied integration.

Postgres cannot drop a value from an enum in place, so the type is recreated and
both dependent columns are recast.

Revision ID: b1f2a3c4d5e6
Revises: 44e5c96de3da
Create Date: 2026-07-16
"""
from typing import Sequence, Union

from alembic import op

revision: str = "b1f2a3c4d5e6"
down_revision: Union[str, None] = "44e5c96de3da"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_NEW = "'TELEGRAM', 'PASTE', 'GITHUB', 'GOOGLE_DORK'"
_OLD = "'TELEGRAM', 'PASTE', 'GITHUB', 'HIBP', 'GOOGLE_DORK'"


def upgrade() -> None:
    # Only the old demo seed could have written these; no collector can. Child
    # table first for FK safety.
    op.execute("DELETE FROM threats WHERE source_type::text = 'HIBP'")
    op.execute("DELETE FROM sources WHERE source_type::text = 'HIBP'")

    op.execute("ALTER TYPE source_type_enum RENAME TO source_type_enum_old")
    op.execute(f"CREATE TYPE source_type_enum AS ENUM ({_NEW})")
    for table in ("threats", "sources"):
        op.execute(
            f"ALTER TABLE {table} ALTER COLUMN source_type TYPE source_type_enum "
            f"USING source_type::text::source_type_enum"
        )
    op.execute("DROP TYPE source_type_enum_old")


def downgrade() -> None:
    op.execute("ALTER TYPE source_type_enum RENAME TO source_type_enum_old")
    op.execute(f"CREATE TYPE source_type_enum AS ENUM ({_OLD})")
    for table in ("threats", "sources"):
        op.execute(
            f"ALTER TABLE {table} ALTER COLUMN source_type TYPE source_type_enum "
            f"USING source_type::text::source_type_enum"
        )
    op.execute("DROP TYPE source_type_enum_old")
