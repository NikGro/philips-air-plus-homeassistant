"""Mappings observed in the Unicorn cloud shadow and its official app branch.

The AC2221 (cloud type \"Cobra\") uses the same register layout; this was reported
working on a real AC2221/13 in issue #16 and is not independently verified here.
"""
from __future__ import annotations

from copy import deepcopy
import math

_UNICORN = {
    "modes": {"Auto": 0, "Sleep": 17, "Turbo": 18, "Medium": 19,
              "Speed1": 1, "Speed2": 2, "Speed3": 3, "Speed4": 4, "Speed5": 5},
    "properties": {"power": "D03102", "mode": "D0310C", "fan_level": "D0310D",
                   "pm25": "D03221", "allergen_index": "D03120",
                   "humidity": "D03125", "temperature": "D03224",
                   "filter_clean_nominal": "D05207", "filter_clean_remaining": "D0520D",
                   "filter_replace_nominal": "D05408", "filter_replace_remaining": "D0540E"},
    "sensors": ["pm25", "allergen_index", "fan_level", "humidity", "temperature",
                "filter_clean_percentage", "filter_clean_hours_remaining",
                "filter_replace_percentage", "filter_replace_hours_remaining"],
    # Reset commands are not verified for this backend; do not guess lifetimes.
    "buttons": [], "switches": [],
}


_WATER_PREFIXES = ("AC3420/", "AC3421/")

# cloud type -> {accepted model prefix: device name}. Type and model must match as a pair.
_SUPPORTED = {
    "Unicorn": {
        "AC3210/": "Philips PureProtect 3200 Series",
        "AC3220/": "Philips PureProtect 3200i",
        "AC3221/": "Philips PureProtect 3200i",
        # Issue #24: the Air+ account reports AC3420/10 as type Unicorn. Experimental: the
        # 3200i register layout is assumed until diagnostics from a real device confirm it.
        "AC3420/": "Philips PureProtect Water",
        "AC3421/": "Philips PureProtect Water",
    },
    "Cobra": {"AC2221/": "Philips PureProtect Quiet 2200 Series"},
}


# key -> (register, ...). Meaning is a guess from an AI-assisted comparison in issue #24, shown raw.
GUESSED_WATER_REGISTERS = {
    "guess_humidify_mode": ("D0311F",),
    "guess_target_humidity": ("D03128",),
    "guess_display_brightness": ("D03130",),
    "guess_child_lock": ("D03135",),
    "guess_ambient_temp": ("D0313B",),
    "guess_wick_total": ("D05212",),
    "guess_wick_remaining": ("D05213",),
}

WATER_TANK_STATES = {0x0000: "ok", 0x8000: "tank_removed", 0xC100: "empty"}


def water_tank_state(raw) -> str | None:
    """Map the D03240 register to ok / tank_removed / empty; any other bit pattern is 'other'."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    return WATER_TANK_STATES.get(int(raw) & 0xFFFF, "other")


def model_config(model: str, device_type: str) -> dict:
    supported = _SUPPORTED.get(device_type) if isinstance(device_type, str) else None
    if not supported or not isinstance(model, str):
        return {}
    name = next((n for prefix, n in supported.items() if model.startswith(prefix)), None)
    if name is None:
        return {}
    config = deepcopy(_UNICORN)
    config["name"] = f"{name} ({model})"
    if model.startswith(_WATER_PREFIXES):
        # Issue #24: D03240 is a 16-bit signed bitmask: 0 ok, 0x8000 tank removed, 0xC100 tank empty
        # (diagnostics of two AC3420/10, one device through all states).
        config["properties"]["water_tank"] = "D03240"
        config["sensors"] = [*config["sensors"], "water_tank"]
        # Alpha: raw values the reporter's AI-assisted comparison guessed at. Unconfirmed, diagnostic only.
        config["properties"].update({k: v[0] for k, v in GUESSED_WATER_REGISTERS.items()})
        config["sensors"] = [*config["sensors"], *GUESSED_WATER_REGISTERS]
    return config


def filter_info(state: dict) -> dict:
    output = {}
    for kind, nominal, remaining in (("clean", "D05207", "D0520D"), ("replace", "D05408", "D0540E")):
        try:
            total, left = float(state[nominal]), float(state[remaining])
        except (KeyError, TypeError, ValueError):
            continue
        if not math.isfinite(total) or not math.isfinite(left) or total <= 0 or left < 0:
            continue
        output.update({f"{kind}_hours_total": total, f"{kind}_hours_remaining": left,
                       f"{kind}_percentage": round(min(100, left / total * 100), 1)})
    return output
