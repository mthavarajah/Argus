"""Walk a debug_traceTransaction(callTracer) tree into internal (non-top-level) ETH transfers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from argus.rpc.types import TraceCall


@dataclass(frozen=True, slots=True)
class InternalTransfer:
    from_address: str
    to_address: str
    amount_raw: int
    log_index: int  # -2, -3, ... in DFS order


def decode_internal_transfers(trace_result: dict[str, Any]) -> list[InternalTransfer]:
    """`trace_result` is the root call frame returned by debug_traceTransaction(callTracer).
    Every non-root CALL with a nonzero value becomes an internal transfer, log_index
    assigned in depth-first order starting at -2 (-1 is reserved for the top-level native transfer).
    """
    root = TraceCall.model_validate(trace_result)
    transfers: list[InternalTransfer] = []
    next_index = -2

    def visit(call: TraceCall, *, is_root: bool) -> None:
        nonlocal next_index
        if not is_root and call.type.upper() == "CALL" and call.to_address and call.value > 0:
            transfers.append(
                InternalTransfer(
                    from_address=call.from_address.lower(),
                    to_address=call.to_address.lower(),
                    amount_raw=call.value,
                    log_index=next_index,
                )
            )
            next_index -= 1
        for child in call.calls:
            visit(child, is_root=False)

    visit(root, is_root=True)
    return transfers
