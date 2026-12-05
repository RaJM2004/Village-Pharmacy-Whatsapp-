"""Add owner WhatsApp credentials and per-pharmacy payment gateway table

Revision ID: 0002_owner_integrations
Revises: 0001_initial
Create Date: 2026-12-04
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_owner_integrations"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("whatsapp_accounts", sa.Column("encrypted_access_token", sa.Text(), nullable=True))
    op.add_column("whatsapp_accounts", sa.Column("encrypted_app_secret", sa.Text(), nullable=True))
    op.add_column("whatsapp_accounts", sa.Column("verify_token", sa.String(length=128), nullable=True))

    op.create_table(
        "pharmacy_payment_gateways",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("pharmacy_id", sa.Uuid(), nullable=False),
        sa.Column("provider", sa.String(length=48), nullable=False, server_default="razorpay"),
        sa.Column("mode", sa.String(length=16), nullable=False, server_default="test"),
        sa.Column("key_id", sa.String(length=255), nullable=True),
        sa.Column("encrypted_key_secret", sa.Text(), nullable=True),
        sa.Column("encrypted_webhook_secret", sa.Text(), nullable=True),
        sa.Column("upi_vpa", sa.String(length=128), nullable=True),
        sa.Column("cod_enabled", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["pharmacy_id"], ["pharmacies.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("pharmacy_id"),
    )


def downgrade() -> None:
    op.drop_table("pharmacy_payment_gateways")
    op.drop_column("whatsapp_accounts", "verify_token")
    op.drop_column("whatsapp_accounts", "encrypted_app_secret")
    op.drop_column("whatsapp_accounts", "encrypted_access_token")
