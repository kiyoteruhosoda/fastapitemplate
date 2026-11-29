"""diagnostic reports

Add ``diagnostic_reports``, the reports the apps send in the quality improvement mode, and seed the
permissions ``diagnostics:view`` / ``diagnostics:write`` (ADR-0109). The table definition lives in
``bounded_contexts/diagnostics/infrastructure/diagnostic_report_model.py`` and the permission values in
``shared/domain/auth/master_data.py`` (seeded by re-running ``seed_master_data``, which is idempotent).

Does not seat the initial administrator (ADR-0078 §3).

Revision ID: diagnostic_reports
Revises: dpop_proof_jtis
Create Date: 2026-11-29

"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.orm import Session

# revision identifiers, used by Alembic.
revision = "diagnostic_reports"
down_revision = "dpop_proof_jtis"
branch_labels = None
depends_on = None

_BIGINT = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
#: What this migration adds (removed on downgrade)
_ADDED_PERMISSIONS = ("diagnostics:view", "diagnostics:write")


def upgrade() -> None:
    op.create_table(
        "diagnostic_reports",
        sa.Column("id", _BIGINT, autoincrement=True, nullable=False),
        sa.Column("tenant_id", _BIGINT, nullable=False),
        sa.Column("report_id", sa.String(length=36), nullable=False),
        sa.Column("sender_user_id", _BIGINT, nullable=False),
        sa.Column("reason", sa.String(length=16), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("received_at", sa.DateTime(), nullable=False),
        sa.Column("app_name", sa.String(length=100), nullable=False),
        sa.Column("app_version", sa.String(length=50), nullable=False),
        sa.Column("app_build_number", sa.String(length=50), nullable=True),
        sa.Column("app_git_commit", sa.String(length=64), nullable=True),
        sa.Column("app_build_date", sa.String(length=64), nullable=True),
        sa.Column("flutter_version", sa.String(length=100), nullable=True),
        sa.Column("dart_version", sa.String(length=100), nullable=True),
        sa.Column("app_is_debug", sa.Boolean(), nullable=False),
        sa.Column("device_platform", sa.String(length=32), nullable=False),
        sa.Column("device_os_version", sa.String(length=200), nullable=True),
        sa.Column("device_model", sa.String(length=200), nullable=True),
        sa.Column("device_locale", sa.String(length=35), nullable=True),
        sa.Column("device_time_zone", sa.String(length=64), nullable=True),
        sa.Column("installation_id", sa.String(length=100), nullable=True),
        sa.Column("log_count", sa.Integer(), nullable=False),
        sa.Column("logs", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["sender_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("tenant_id", "report_id", name="uq_diagnostic_reports_tenant_report"),
    )
    op.create_index("ix_diagnostic_reports_tenant_id", "diagnostic_reports", ["tenant_id"])
    op.create_index("ix_diagnostic_reports_sender_user_id", "diagnostic_reports", ["sender_user_id"])
    op.create_index("ix_diagnostic_reports_received_at", "diagnostic_reports", ["received_at"])

    from shared.infrastructure.master_data_seeder import seed_master_data

    session = Session(bind=op.get_bind())
    seed_master_data(session)
    session.flush()


def downgrade() -> None:
    from shared.infrastructure.models import Permission, role_permissions

    bind = op.get_bind()
    session = Session(bind=bind)
    for code in _ADDED_PERMISSIONS:
        permission = session.query(Permission).filter(Permission.code == code).one_or_none()
        if permission is not None:
            bind.execute(role_permissions.delete().where(role_permissions.c.permission_id == permission.id))
            session.delete(permission)
    session.flush()

    op.drop_index("ix_diagnostic_reports_received_at", table_name="diagnostic_reports")
    op.drop_index("ix_diagnostic_reports_sender_user_id", table_name="diagnostic_reports")
    op.drop_index("ix_diagnostic_reports_tenant_id", table_name="diagnostic_reports")
    op.drop_table("diagnostic_reports")
