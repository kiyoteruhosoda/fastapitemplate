"""app device kind

Adds ``kind`` (``token`` / ``fid``) to ``app_device_tokens`` (ADR-0111). Apps on firebase_messaging 17+
register a Firebase Installation ID (FID) instead of a registration token. The column records which one it
is and picks the field used when sending (``message.token`` / ``message.fid``). Every existing row is a
registration token, so it is filled with ``token``. No row is deleted or rewritten. The canonical definition
is ``bounded_contexts/notification/infrastructure/notification_models.py``.

Revision ID: app_device_kind
Revises: diagnostic_reports
Create Date: 2026-12-09

"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "app_device_kind"
down_revision = "diagnostic_reports"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("app_device_tokens") as batch:
        batch.add_column(sa.Column("kind", sa.String(8), nullable=False, server_default="token"))


def downgrade() -> None:
    with op.batch_alter_table("app_device_tokens") as batch:
        batch.drop_column("kind")
