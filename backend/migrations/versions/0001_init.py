"""init schema

Revision ID: 0001_init
Revises:
Create Date: 2026-12-13
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_init"
down_revision: str | None = None
branch_labels: Sequence[str] | None = None
depends_on: Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "blocks",
        sa.Column("chain_id", sa.Integer(), nullable=False),
        sa.Column("number", sa.BigInteger(), nullable=False),
        sa.Column("hash", sa.String(66), nullable=False),
        sa.Column("parent_hash", sa.String(66), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.Column("tx_count", sa.Integer(), nullable=False),
        sa.Column("indexed_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("chain_id", "number"),
    )
    op.create_index("ix_blocks_chain_hash", "blocks", ["chain_id", "hash"], unique=True)

    op.create_table(
        "transfers",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("chain_id", sa.Integer(), nullable=False),
        sa.Column("block_number", sa.BigInteger(), nullable=False),
        sa.Column("block_hash", sa.String(66), nullable=False),
        sa.Column("tx_hash", sa.String(66), nullable=False),
        sa.Column("log_index", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("token_address", sa.String(42), nullable=True),
        sa.Column("from_address", sa.String(42), nullable=False),
        sa.Column("to_address", sa.String(42), nullable=False),
        sa.Column("amount_raw", sa.Numeric(78, 0), nullable=False),
        sa.Column("amount", sa.Numeric(38, 18), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("kind IN ('native','erc20','internal')", name="ck_transfer_kind"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ux_transfer", "transfers", ["chain_id", "tx_hash", "log_index"], unique=True)
    op.create_index("ix_transfers_from", "transfers", ["chain_id", "from_address", sa.text("block_number DESC")])
    op.create_index("ix_transfers_to", "transfers", ["chain_id", "to_address", sa.text("block_number DESC")])
    op.create_index("ix_transfers_block", "transfers", ["chain_id", "block_number"])

    op.create_table(
        "tokens",
        sa.Column("chain_id", sa.Integer(), nullable=False),
        sa.Column("address", sa.String(42), nullable=False),
        sa.Column("symbol", sa.String(32), nullable=False),
        sa.Column("decimals", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(512), nullable=False),
        sa.PrimaryKeyConstraint("chain_id", "address"),
    )

    op.create_table(
        "labels",
        sa.Column("address", sa.String(42), nullable=False),
        sa.Column("name", sa.String(256), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("source", sa.String(512), nullable=False),
        sa.CheckConstraint(
            "category IN ('exchange','defi','bridge','mixer','sanctioned','scam','other')",
            name="ck_label_category",
        ),
        sa.PrimaryKeyConstraint("address"),
    )

    op.create_table(
        "sanctioned_addresses",
        sa.Column("address", sa.String(42), nullable=False),
        sa.Column("program", sa.String(64), nullable=False),
        sa.Column("source", sa.String(512), nullable=False),
        sa.Column("added_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("address"),
    )

    op.create_table(
        "alerts",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column("chain_id", sa.Integer(), nullable=False),
        sa.Column("tx_hash", sa.String(66), nullable=False),
        sa.Column("block_number", sa.BigInteger(), nullable=False),
        sa.Column("severity", sa.String(16), nullable=False),
        sa.Column("hop", sa.Integer(), nullable=False),
        sa.Column("sanctioned_address", sa.String(42), nullable=False),
        sa.Column("counterparty", sa.String(42), nullable=False),
        sa.Column("amount", sa.Numeric(38, 18), nullable=False),
        sa.Column("token_symbol", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("reorged", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.CheckConstraint("severity IN ('critical','high','medium')", name="ck_alert_severity"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_alerts_chain_block", "alerts", ["chain_id", "block_number"])

    op.create_table(
        "indexer_state",
        sa.Column("chain_id", sa.Integer(), nullable=False),
        sa.Column("last_indexed_block", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("last_finalized_block", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("head_block", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        sa.Column("blocks_per_sec", sa.Numeric(10, 3), server_default=sa.text("0"), nullable=False),
        sa.Column("reorg_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("last_reorg_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("chain_id"),
    )


def downgrade() -> None:
    op.drop_table("indexer_state")
    op.drop_index("ix_alerts_chain_block", table_name="alerts")
    op.drop_table("alerts")
    op.drop_table("sanctioned_addresses")
    op.drop_table("labels")
    op.drop_table("tokens")
    op.drop_index("ix_transfers_block", table_name="transfers")
    op.drop_index("ix_transfers_to", table_name="transfers")
    op.drop_index("ix_transfers_from", table_name="transfers")
    op.drop_index("ux_transfer", table_name="transfers")
    op.drop_table("transfers")
    op.drop_index("ix_blocks_chain_hash", table_name="blocks")
    op.drop_table("blocks")
