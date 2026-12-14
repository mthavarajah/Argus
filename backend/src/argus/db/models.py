"""SQLAlchemy 2.0 models matching AGENTS.md §5. All addresses are stored lowercase hex."""

from __future__ import annotations

import datetime as dt

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Numeric,
    PrimaryKeyConstraint,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Block(Base):
    __tablename__ = "blocks"

    chain_id: Mapped[int] = mapped_column(Integer)
    number: Mapped[int] = mapped_column(BigInteger)
    hash: Mapped[str] = mapped_column(String(66))
    parent_hash: Mapped[str] = mapped_column(String(66))
    timestamp: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))
    tx_count: Mapped[int] = mapped_column(Integer)
    indexed_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        PrimaryKeyConstraint("chain_id", "number"),
        Index("ix_blocks_chain_hash", "chain_id", "hash", unique=True),
    )


class Transfer(Base):
    __tablename__ = "transfers"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    chain_id: Mapped[int] = mapped_column(Integer)
    block_number: Mapped[int] = mapped_column(BigInteger)
    block_hash: Mapped[str] = mapped_column(String(66))
    tx_hash: Mapped[str] = mapped_column(String(66))
    log_index: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(16))
    token_address: Mapped[str | None] = mapped_column(String(42), nullable=True)
    from_address: Mapped[str] = mapped_column(String(42))
    to_address: Mapped[str] = mapped_column(String(42))
    amount_raw: Mapped[int] = mapped_column(Numeric(78, 0))
    amount: Mapped[float] = mapped_column(Numeric(38, 18))
    timestamp: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint("kind IN ('native','erc20','internal')", name="ck_transfer_kind"),
        UniqueConstraint("chain_id", "tx_hash", "log_index", name="ux_transfer"),
        Index("ix_transfers_from", "chain_id", "from_address", "block_number"),
        Index("ix_transfers_to", "chain_id", "to_address", "block_number"),
        Index("ix_transfers_block", "chain_id", "block_number"),
    )


class Token(Base):
    __tablename__ = "tokens"

    chain_id: Mapped[int] = mapped_column(Integer)
    address: Mapped[str] = mapped_column(String(42))
    symbol: Mapped[str] = mapped_column(String(32))
    decimals: Mapped[int] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(String(512))

    __table_args__ = (PrimaryKeyConstraint("chain_id", "address"),)


class Label(Base):
    __tablename__ = "labels"

    address: Mapped[str] = mapped_column(String(42), primary_key=True)
    name: Mapped[str] = mapped_column(String(256))
    category: Mapped[str] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(512))

    __table_args__ = (
        CheckConstraint(
            "category IN ('exchange','defi','bridge','mixer','sanctioned','scam','other')",
            name="ck_label_category",
        ),
    )


class SanctionedAddress(Base):
    __tablename__ = "sanctioned_addresses"

    address: Mapped[str] = mapped_column(String(42), primary_key=True)
    program: Mapped[str] = mapped_column(String(64))
    source: Mapped[str] = mapped_column(String(512))
    added_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    chain_id: Mapped[int] = mapped_column(Integer)
    tx_hash: Mapped[str] = mapped_column(String(66))
    block_number: Mapped[int] = mapped_column(BigInteger)
    severity: Mapped[str] = mapped_column(String(16))
    hop: Mapped[int] = mapped_column(Integer)
    sanctioned_address: Mapped[str] = mapped_column(String(42))
    counterparty: Mapped[str] = mapped_column(String(42))
    amount: Mapped[float] = mapped_column(Numeric(38, 18))
    token_symbol: Mapped[str] = mapped_column(String(32))
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reorged: Mapped[bool] = mapped_column(Boolean, default=False)

    __table_args__ = (CheckConstraint("severity IN ('critical','high','medium')", name="ck_alert_severity"),)


class IndexerState(Base):
    __tablename__ = "indexer_state"

    chain_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    last_indexed_block: Mapped[int] = mapped_column(BigInteger, default=0)
    last_finalized_block: Mapped[int] = mapped_column(BigInteger, default=0)
    head_block: Mapped[int] = mapped_column(BigInteger, default=0)
    blocks_per_sec: Mapped[float] = mapped_column(Numeric(10, 3), default=0)
    reorg_count: Mapped[int] = mapped_column(Integer, default=0)
    last_reorg_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
