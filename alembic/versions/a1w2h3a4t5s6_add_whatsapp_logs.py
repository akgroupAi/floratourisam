"""add whatsapp_logs table

Audit trail for WhatsApp template messages sent through the Meta Cloud API,
mirroring email_logs. One row per send attempt, success or failure.

Revision ID: a1w2h3a4t5s6
Revises: 6d7a99e3eb2d
Create Date: 2026-11-28

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers
revision = "a1w2h3a4t5s6"
down_revision = "6d7a99e3eb2d"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "whatsapp_logs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("to_phone", sa.String(length=20), nullable=False),
        sa.Column("template_name", sa.String(length=100), nullable=False),
        sa.Column("language", sa.String(length=10), nullable=True),
        sa.Column("body_params", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("provider", sa.String(length=50), nullable=True),
        sa.Column("provider_message_id", sa.String(length=255), nullable=True),
        sa.Column("audit_metadata", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=True),
        sa.Column("updated_by", sa.UUID(), nullable=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("deleted_by", sa.UUID(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["updated_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_whatsapp_logs_user_id", "whatsapp_logs", ["user_id"])
    op.create_index("ix_whatsapp_logs_provider_message_id", "whatsapp_logs", ["provider_message_id"])
    op.create_index("ix_whatsapp_logs_is_deleted", "whatsapp_logs", ["is_deleted"])


def downgrade() -> None:
    op.drop_index("ix_whatsapp_logs_is_deleted", table_name="whatsapp_logs")
    op.drop_index("ix_whatsapp_logs_provider_message_id", table_name="whatsapp_logs")
    op.drop_index("ix_whatsapp_logs_user_id", table_name="whatsapp_logs")
    op.drop_table("whatsapp_logs")
