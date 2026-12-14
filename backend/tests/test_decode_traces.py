from __future__ import annotations

from argus.decode.traces import decode_internal_transfers


def test_root_call_itself_is_excluded() -> None:
    trace = {
        "type": "CALL",
        "from": "0xroot",
        "to": "0xtarget",
        "value": "0xde0b6b3a7640000",  # 1 ETH — would count if root weren't excluded
        "calls": [],
    }
    assert decode_internal_transfers(trace) == []


def test_nested_calls_with_value_become_internal_transfers_in_dfs_order() -> None:
    trace = {
        "type": "CALL",
        "from": "0xroot",
        "to": "0xcontract",
        "value": "0x0",
        "calls": [
            {
                "type": "CALL",
                "from": "0xcontract",
                "to": "0xalice",
                "value": "0x1",
                "calls": [
                    {
                        "type": "CALL",
                        "from": "0xcontract",
                        "to": "0xbob",
                        "value": "0x2",
                        "calls": [],
                    }
                ],
            },
            {
                "type": "CALL",
                "from": "0xcontract",
                "to": "0xcarol",
                "value": "0x3",
                "calls": [],
            },
        ],
    }
    transfers = decode_internal_transfers(trace)
    assert [t.log_index for t in transfers] == [-2, -3, -4]
    assert [t.to_address for t in transfers] == ["0xalice", "0xbob", "0xcarol"]
    assert [t.amount_raw for t in transfers] == [1, 2, 3]


def test_zero_value_calls_are_skipped() -> None:
    trace = {
        "type": "CALL",
        "from": "0xroot",
        "to": "0xcontract",
        "value": "0x0",
        "calls": [{"type": "CALL", "from": "0xcontract", "to": "0xalice", "value": "0x0", "calls": []}],
    }
    assert decode_internal_transfers(trace) == []


def test_staticcall_is_not_a_value_transfer() -> None:
    trace = {
        "type": "CALL",
        "from": "0xroot",
        "to": "0xcontract",
        "value": "0x0",
        "calls": [{"type": "STATICCALL", "from": "0xcontract", "to": "0xalice", "value": "0x5", "calls": []}],
    }
    assert decode_internal_transfers(trace) == []
