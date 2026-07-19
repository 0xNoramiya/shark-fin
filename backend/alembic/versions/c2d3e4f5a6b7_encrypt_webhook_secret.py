"""Encrypt webhook signing secrets at rest

The column held the subscriber's shared secret in plaintext, and dispatch echoed
that same value back in an X-SHARK-Fin-Key header on every single delivery — so
the secret was both stored readable and transmitted continuously. It is replaced
by a Fernet-encrypted signing secret, used to HMAC each payload and never sent.

Existing rows cannot be migrated: encrypting them here would require the app's
key inside a migration, and the values are demo subscribers in any case. They
are dropped, and subscribers re-register (which is also the only way to hand
them the new signature scheme).

Revision ID: c2d3e4f5a6b7
Revises: b1f2a3c4d5e6
Create Date: 2026-07-16
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "c2d3e4f5a6b7"
down_revision: Union[str, None] = "b1f2a3c4d5e6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Plaintext secrets are unusable under the new scheme and must not survive.
    op.execute("DELETE FROM webhook_subscriptions")
    op.drop_column("webhook_subscriptions", "api_key")
    op.add_column(
        "webhook_subscriptions",
        sa.Column(
            "secret_ciphertext", sa.String(length=512), nullable=False,
            comment=(
                "Fernet-encrypted signing secret. Used to HMAC each payload; "
                "never transmitted. Was previously the plaintext key, echoed "
                "back to the subscriber in a header on every dispatch."
            ),
        ),
    )


def downgrade() -> None:
    op.execute("DELETE FROM webhook_subscriptions")
    op.drop_column("webhook_subscriptions", "secret_ciphertext")
    op.add_column(
        "webhook_subscriptions",
        sa.Column(
            "api_key", sa.String(length=255), nullable=False,
            comment="Subscriber's own key sent in X-SHARK-Fin-Key header",
        ),
    )
