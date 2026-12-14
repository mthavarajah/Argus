from __future__ import annotations

from argus.decode.erc20 import TRANSFER_TOPIC0, decode_transfer_log
from argus.rpc.types import RpcLog


def _log(**overrides: object) -> RpcLog:
    base = {
        "address": "0xA0b86991c6218b36c1D19D4a2e9Eb0cE3606eB48",
        "topics": [
            TRANSFER_TOPIC0,
            "0x000000000000000000000000f977814e90da44bfa03b6295a0616a897441acec",
            "0x0000000000000000000000007a250d5630b4cf539739df2c5dacb4c659f2488d",
        ],
        "data": "0x0000000000000000000000000000000000000000000000000000000005f5e100",
        "blockNumber": "0x64",
        "blockHash": "0x" + "ab" * 32,
        "transactionHash": "0x" + "cd" * 32,
        "logIndex": "0x3",
        "removed": False,
    }
    base.update(overrides)
    return RpcLog.model_validate(base)


def test_decodes_standard_transfer() -> None:
    decoded = decode_transfer_log(_log())
    assert decoded is not None
    assert decoded.token_address == "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48"
    assert decoded.amount_raw == 100_000_000
    assert decoded.block_number == 100
    assert decoded.log_index == 3


def test_from_and_to_addresses_are_last_20_bytes_of_topic() -> None:
    decoded = decode_transfer_log(_log())
    assert decoded is not None
    assert decoded.from_address == "0xf977814e90da44bfa03b6295a0616a897441acec"
    assert decoded.to_address == "0x7a250d5630b4cf539739df2c5dacb4c659f2488d"


def test_ignores_wrong_topic0() -> None:
    log = _log(topics=["0x" + "11" * 32, "0x" + "00" * 32, "0x" + "00" * 32])
    assert decode_transfer_log(log) is None


def test_ignores_erc721_four_topic_transfer() -> None:
    # ERC-721 Transfer has tokenId indexed too -> 4 topics total.
    log = _log(
        topics=[
            TRANSFER_TOPIC0,
            "0x" + "00" * 31 + "01",
            "0x" + "00" * 31 + "02",
            "0x" + "00" * 31 + "03",
        ]
    )
    assert decode_transfer_log(log) is None


def test_ignores_malformed_data_length() -> None:
    log = _log(data="0x1234")
    assert decode_transfer_log(log) is None
