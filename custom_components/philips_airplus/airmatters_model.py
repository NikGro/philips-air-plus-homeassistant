"""Mappings observed in the Unicorn cloud shadow and its official app branch.

The AC2221 (cloud type \"Cobra\") uses the same register layout; this was reported
working on a real AC2221/13 in issue #16 and is not independently verified here.
"""
from __future__ import annotations

from copy import deepcopy
import math

from .airmatters import describe_unsupported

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

# Older purifiers such as the AC4236 publish the classic CoAP keys (pwr, mode, om, ...) in
# their Air+ cloud shadow. Presets, speeds and the cl, uil and aqil values follow the AC4236
# class of kongo09/philips-airpurifier-coap and its PhilipsGenericFan base class.
_CLASSIC_AC4236 = {
    "protocol": "classic",
    # preset -> keys written and matched against the reported state
    "modes": {"Auto": {"pwr": "1", "mode": "AG"},
              "Sleep": {"pwr": "1", "mode": "S", "om": "s"},
              "Allergy Sleep": {"pwr": "1", "mode": "AS", "om": "as"},
              "Speed1": {"pwr": "1", "mode": "M", "om": "1"},
              "Speed2": {"pwr": "1", "mode": "M", "om": "2"},
              "Turbo": {"pwr": "1", "mode": "T", "om": "t"}},
    "speeds": ["Sleep", "Speed1", "Speed2", "Turbo"],
    "properties": {"power": "pwr", "mode": "mode", "fan_level": "om", "pm25": "pm25",
                   "allergen_index": "iaql", "tvoc": "tvoc", "rssi": "rssi", "error_code": "err"},
    "sensors": ["pm25", "allergen_index", "tvoc",
                "filter_prefilter_percentage", "filter_prefilter_hours_remaining",
                "filter_hepa_percentage", "filter_hepa_hours_remaining",
                "filter_carbon_percentage", "filter_carbon_hours_remaining",
                "error_code", "rssi"],
    "switches": ["child_lock", "display_light"],
    # aqil is 0..100 in the CoAP definition; only these steps are offered. The ddp values are
    # the CoAP map of the models with a gas sensor (0 IAI, 1 PM2.5, 2 gas), because the AC4236
    # reports and accepts 2.
    "selects": {"preferred_index": {"key": "ddp", "icon": "mdi:monitor-eye",
                                    "options": {"0": "allergen_index", "1": "pm25", "2": "gas"}},
                "display_brightness": {"key": "aqil", "icon": "mdi:brightness-6",
                                       "options": {0: "0", 25: "25", 50: "50", 75: "75", 100: "100"}}},
    "switch_values": {"power": ["pwr", "1", "0"], "child_lock": ["cl", True, False],
                      "display_light": ["uil", "1", "0"]},
    # the only keys and values ever written for this profile
    "writable": {"pwr": ["0", "1"], "mode": ["AG", "S", "AS", "M", "T"],
                 "om": ["s", "as", "1", "2", "t"], "cl": [True, False], "uil": ["0", "1"],
                 "aqil": [0, 25, 50, 75, 100], "ddp": ["0", "1", "2"]},
    "buttons": [],
}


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
        "AC0950/": "Philips 900 Series",
    },
    "Cobra": {"AC2221/": "Philips PureProtect Quiet 2200 Series"},
    # Issue #36: Series 5000 humidifier, from the reporter's own device logs.
    "Stargazer": {"HU5710/": "Philips Humidifier 5000 Series"},
    # Classic CoAP keys in the cloud shadow, see _CLASSIC_AC4236.
    "AC4236": {"AC4236/": "Philips AC4236"},
}

_STARGAZER = {
    # Observed in the reporter's logs: Auto 0, Sleep 17, Medium 19, High 65. Low (18) has not been seen yet.
    "modes": {"Auto": 0, "Sleep": 17, "Medium": 19, "High": 65},
    "extra_modes": (65,),   # mode values the transport accepts for this model only
    "properties": {"power": "D03102", "mode": "D0310C", "fan_level": "D0310D",
                   "humidity": "D03125", "temperature": "D03224",
                   "water_tank": "D03240", "target_humidity": "D03128",
                   "filter_clean_nominal": "D05207", "filter_clean_remaining": "D0520D",
                   "filter_replace_nominal": "D05408", "filter_replace_remaining": "D0540E"},
    "sensors": ["fan_level", "humidity", "temperature", "water_tank", "target_humidity",
                "filter_clean_percentage", "filter_clean_hours_remaining",
                "filter_replace_percentage", "filter_replace_hours_remaining"],
    # Tank bitmask of this model: 0 ok, 0xC100 empty, 0xC400 removed (differs from the AC3420/AC3421).
    "tank_states": {0x0000: "ok", 0xC100: "empty", 0xC400: "tank_removed"},
    # Writes other than power and mode are not verified from Home Assistant on this model.
    "buttons": [], "switches": [],
}

# cloud type -> profile; other types use _UNICORN
_PROFILES = {"Stargazer": _STARGAZER, "AC4236": _CLASSIC_AC4236}

# Target humidity the AC3420/AC3421 accept (issue #24: 30 and 80 end in the device's full-power mode).
WATER_TARGET_HUMIDITY = (40, 50, 60, 70)


# Issue #24, confirmed by the reporter's two AC3420/10 through the app (diagnostics + activity logs).
CONTROL_REGISTERS = {"target_humidity": "D03128", "light_mode": "D03135", "mood_colour": "D03137",
                     "beep": "D03130", "light_brightness": "D03105", "fan_mode": "D0310C", "fan_speed": "D0310C"}
LIGHT_MODES = {0: "off", 1: "air_quality", 2: "mood_light"}
WATER_REGISTERS = {
    "target_humidity": "D03128",   # target humidity in %
    "wick_hours_total": "D05212",  # humidifier wick lifetime, hours
    "wick_hours_remaining": "D05213",
    "beep": "D03130",              # 100 = key beep on, 0 = off
    "light_mode": "D03135",        # 0 off, 1 air quality, 2 mood light
    "humidifier_active": "D0311F",  # flips 0/1 about every minute; meaning unconfirmed
}


def light_mode_state(raw) -> str | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    return LIGHT_MODES.get(int(raw), "other")


def beep_state(raw) -> str | None:
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    return {100: "on", 0: "off"}.get(int(raw), "other")


WATER_TANK_STATES = {0x0000: "ok", 0x8000: "tank_removed", 0xC100: "empty"}


def water_tank_state(raw, states=None) -> str | None:
    """Map the D03240 register to ok / tank_removed / empty; any other bit pattern is 'other'."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    return (states or WATER_TANK_STATES).get(int(raw) & 0xFFFF, "other")


def model_config(model: str, device_type: str) -> dict:
    supported = _SUPPORTED.get(device_type) if isinstance(device_type, str) else None
    if not supported or not isinstance(model, str):
        return {}
    name = next((n for prefix, n in supported.items() if model.startswith(prefix)), None)
    if name is None:
        return {}
    config = deepcopy(_PROFILES.get(device_type, _UNICORN))
    config["name"] = f"{name} ({model})"
    if model.startswith(_WATER_PREFIXES):
        # Issue #24: D03240 is a 16-bit signed bitmask: 0 ok, 0x8000 tank removed, 0xC100 tank empty
        # (diagnostics of two AC3420/10, one device through all states).
        config["properties"]["water_tank"] = "D03240"
        config["properties"].update(WATER_REGISTERS)
        config["sensors"] = [*config["sensors"], "water_tank", *WATER_REGISTERS, "wick_percentage"]
        config["controls"] = ["target_humidity", "fan_mode", "fan_speed", "light_mode", "beep", "light_brightness"]
    return config


def read_only_config(model: str, device_type: str) -> dict:
    """Read-only profile for cloud models without a verified register layout.

    No modes, properties or controls are mapped, so no command can be sent. The
    coordinator only collects the reported shadow so a mapping can be written later.
    """
    label = describe_unsupported({"modelid": model, "type": device_type})
    return {"name": f"Philips {label}", "read_only": True,
            "modes": {}, "properties": {}, "sensors": [], "buttons": [], "switches": []}


def cloud_config(model: str, device_type: str) -> dict:
    """Verified mapping if known, otherwise the read-only profile."""
    return model_config(model, device_type) or read_only_config(model, device_type)


CLASSIC_FILTERS = (("prefilter", "fltsts0", "flttotal0", None),
                    ("hepa", "fltsts1", "flttotal1", "fltt1"),
                    ("carbon", "fltsts2", "flttotal2", "fltt2"))
_NOT_FITTED = 65535  # reported for both values when a filter slot is not fitted (type "none")


def classic_filter_info(state: dict) -> dict:
    """Hours left and percentage per filter, as the CoAP integration computes them."""
    output = {}
    for kind, remaining, nominal, type_key in CLASSIC_FILTERS:
        try:
            left, total = float(state[remaining]), float(state[nominal])
        except (KeyError, TypeError, ValueError):
            continue
        if (not math.isfinite(total) or not math.isfinite(left) or total <= 0 or left < 0
                or total == _NOT_FITTED or left == _NOT_FITTED
                or (type_key and state.get(type_key) == "none")):
            continue
        output.update({f"{kind}_hours_total": total, f"{kind}_hours_remaining": left,
                       f"{kind}_percentage": round(min(100, left / total * 100))})
        if type_key and isinstance(state.get(type_key), str):
            output[f"{kind}_type"] = state[type_key]
    return output


def filter_info_for(config: dict, state: dict) -> dict:
    if config.get("protocol") == "classic":
        return classic_filter_info(state)
    return filter_info(state)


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
    try:
        total, left = float(state["D05212"]), float(state["D05213"])
        if total > 0 and 0 <= left and math.isfinite(total) and math.isfinite(left):
            output["wick_percentage"] = round(min(100, left / total * 100), 1)
    except (KeyError, TypeError, ValueError):
        pass
    return output
