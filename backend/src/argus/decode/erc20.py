"""Decode ERC-20 `Transfer(address indexed from, address indexed to, uint256 value)` logs."""

from __future__ import annotations

from dataclasses import dataclass

from argus.rpc.types import RpcLog

TRANSFER_TOPIC0 = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"


@dataclass(frozen=True, slots=True)
class DecodedTransfer:
    token_address: str
    from_address: str
    to_address: str
    amount_raw: int
    block_number: int
    block_hash: str
    tx_hash: str
    log_index: int


def _topic_to_address(topic: str) -> str:
    return ("0x" + topic[-40:]).lower()


def decode_transfer_log(log: RpcLog) -> DecodedTransfer | None:
    """Returns None for anything that isn't a standard 3-indexed-arg ERC-20 Transfer
    (notably: ERC-721 Transfer, which has 4 topics because tokenId is indexed too)."""
    if not log.topics or log.topics[0].lower() != TRANSFER_TOPIC0:
        return None
    if len(log.topics) != 3:
        return None
    data = log.data[2:] if log.data.startswith("0x") else log.data
    if len(data) != 64:
        return None

    return DecodedTransfer(
        token_address=log.address.lower(),
        from_address=_topic_to_address(log.topics[1]),
        to_address=_topic_to_address(log.topics[2]),
        amount_raw=int(data, 16),
        block_number=log.block_number,
        block_hash=log.block_hash,
        tx_hash=log.transaction_hash,
        log_index=log.log_index,
    )
