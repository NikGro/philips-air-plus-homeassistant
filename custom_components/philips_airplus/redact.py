"""Allow list for shadow data shown in diagnostics, sensor attributes and debug logs.

Only the fields listed here are shown, and only with a value that passes the check of that
field. A listed field with any other value shows OMITTED. Every other key is counted and never
named, because a key can be an identifier itself. Nested data, metadata and client tokens are
not shown at all.

To map a new model, review its fields and add them here.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

OMITTED = "**OMITTED**"


def _int(low: int, high: int) -> Callable[[Any], bool]:
    return lambda value: type(value) is int and low <= value <= high


def _one_of(*allowed: Any) -> Callable[[Any], bool]:
    # Exact type as well, so 1 does not pass for True or "1".
    return lambda value: any(type(value) is type(item) and value == item for item in allowed)


# Numeric D registers known from models.yaml, the cloud profiles and the recorded test states.
# They are 16-bit, some signed (D03240). D01S03 (name), D01S06 and D01S0D (serial) are left out.
_REGISTERS = (
    "D01102", "D01107", "D01108", "D01109", "D0110A", "D0110C", "D0110F", "D01213",
    "D03102", "D03103", "D03104", "D03105", "D0310A", "D0310C", "D0310D", "D03110", "D0311F",
    "D03120", "D03125", "D03128", "D0312A", "D0312B", "D0312C", "D03130", "D03134", "D03135",
    "D03137", "D03138", "D03139", "D0313A", "D0313B", "D03211", "D03221", "D03224", "D03240",
    "D05207", "D0520D", "D05212", "D05213", "D05408", "D0540E",
)
_WORD = _int(0, 0xFFFF)

REVIEWED_FIELDS: dict[str, Callable[[Any], bool]] = {
    **dict.fromkeys(_REGISTERS, _int(-0x8000, 0xFFFF)),
    # Classic keys (AC4236)
    "pwr": _one_of("0", "1"),
    "mode": _one_of("AG", "S", "AS", "M", "T"),
    "om": _one_of("0", "1", "2", "s", "as", "t"),
    "uil": _one_of("0", "1"),
    "cl": _one_of(True, False),
    "ddp": _one_of("0", "1", "2"),
    "rddp": _one_of("0", "1", "2"),
    "aqil": _int(0, 100),
    "rssi": _int(-127, 0),
    **dict.fromkeys(("pm25", "iaql", "tvoc", "err", "fltsts0", "fltsts1", "fltsts2",
                     "flttotal0", "flttotal1", "flttotal2"), _WORD),
    "fltt1": _one_of("A3", "none"),
    "fltt2": _one_of("C7", "none"),
}


def reviewed_value(key: Any, value: Any) -> Any:
    """Return the value of a reviewed field, or OMITTED if field or value is not reviewed."""
    check = REVIEWED_FIELDS.get(key) if isinstance(key, str) else None
    return value if check is not None and check(value) else OMITTED


def reviewed_fields(mapping: Any) -> dict[str, Any]:
    """Return the reviewed fields of a flat state. Other keys are dropped without their name."""
    if not isinstance(mapping, dict):
        return {}
    return {key: reviewed_value(key, value) for key, value in mapping.items()
            if isinstance(key, str) and key in REVIEWED_FIELDS}


def omitted_count(mapping: Any) -> int:
    """Number of keys that reviewed_fields() drops."""
    return len(mapping) - len(reviewed_fields(mapping)) if isinstance(mapping, dict) else 0


def reviewed_payload(payload: dict) -> dict[str, Any]:
    """Reduce a shadow message to the reviewed fields of its reported and desired states."""
    out: dict[str, Any] = {}
    for name, document in (("", payload), ("current.", payload.get("current")),
                           ("previous.", payload.get("previous"))):
        state = document.get("state") if isinstance(document, dict) else None
        if not isinstance(state, dict):
            continue
        for section in ("reported", "desired"):
            if isinstance(state.get(section), dict):
                out[f"{name}{section}"] = reviewed_fields(state[section])
                out[f"{name}{section}_omitted"] = omitted_count(state[section])
    if _int(400, 599)(payload.get("code")):  # error code of a /rejected message
        out["code"] = payload["code"]
    return out
