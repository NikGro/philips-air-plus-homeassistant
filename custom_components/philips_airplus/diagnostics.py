"""Diagnostics for Philips Air+ ("Download diagnostics" on the device or integration page).

The report is meant for bug reports and for adding new models. It contains the cloud type and
model, the setup option, the connection state and the device shadow as key/value pairs.
Account data, device identifiers, tokens, keys, e-mail addresses and network identifiers are
redacted before anything leaves Home Assistant.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import HomeAssistant

from .const import (
    CONF_AUTH_MODE,
    CONF_DEVICE_MODEL,
    CONF_DEVICE_TYPE,
    DOMAIN,
)

# Config-entry keys that identify the account or the device, or that authenticate.
TO_REDACT = {
    "access_token", "refresh_token", "token", "user_id", "device_id", "device_uuid",
    "device_name", "signing_key", "client_id", "email", "username", "password", "uuid",
}
# Shadow/state keys that must never be shown, whatever their value.
_SENSITIVE_KEY = re.compile(
    r"token|secret|serial|mac|ssid|bssid|password|passwd|device.?id|client.?id|uuid|e-?mail|"
    r"^ip$|ip.?addr|^name$|^key$|signature|wifi|cert|auth",
    re.IGNORECASE,
)
_SENSITIVE_VALUE = re.compile(
    r"([0-9a-f]{2}[:-]){5}[0-9a-f]{2}"               # MAC address
    r"|\b(?:\d{1,3}\.){3}\d{1,3}\b"                  # IPv4
    r"|[^\s@]+@[^\s@]+\.[^\s@]+"                     # e-mail
    r"|[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}",  # UUID
    re.IGNORECASE,
)
REDACTED = "**REDACTED**"
_MAX_VALUE_LENGTH = 200


def _clean_value(value: Any) -> Any:
    if isinstance(value, (bool, int, float)) or value is None:
        return value
    if isinstance(value, str):
        if _SENSITIVE_VALUE.search(value):
            return REDACTED
        return value[:_MAX_VALUE_LENGTH]
    if isinstance(value, (list, tuple)):
        return [_clean_value(item) for item in value[:50]]
    if isinstance(value, dict):
        return _clean_mapping(value)
    return type(value).__name__


def _clean_mapping(mapping: dict) -> dict:
    out: dict[str, Any] = {}
    for key, value in mapping.items():
        key = str(key)
        out[key] = REDACTED if _SENSITIVE_KEY.search(key) else _clean_value(value)
    return out


def _version() -> str | None:
    try:
        return json.loads((Path(__file__).parent / "manifest.json").read_text())["version"]
    except (OSError, ValueError, KeyError):
        return None


def build_report(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    coordinator = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    model_config = getattr(coordinator, "_model_config", None) or {}
    state_source = getattr(coordinator, "device_state", None)
    if state_source is None and coordinator is not None:
        state_source = getattr(coordinator, "data", None)
    shadow = _clean_mapping(state_source) if isinstance(state_source, dict) else {}
    known = set()
    for group in ("properties", "ports"):
        values = model_config.get(group)
        if isinstance(values, dict):
            known.update(str(v) for v in values.values() if isinstance(v, str))
    report: dict[str, Any] = {
        "integration_version": _version(),
        "home_assistant_version": HA_VERSION,
        "setup_option": entry.data.get(CONF_AUTH_MODE),
        "cloud_type": entry.data.get(CONF_DEVICE_TYPE),
        "model": entry.data.get(CONF_DEVICE_MODEL),
        "model_supported": bool(model_config),
        "model_name": model_config.get("name"),
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "coordinator": None,
        "shadow": shadow,
        "shadow_fields_not_in_model_mapping": sorted(k for k in shadow if known and k not in known),
    }
    if coordinator is not None:
        report["coordinator"] = {
            "class": type(coordinator).__name__,
            "last_update_success": getattr(coordinator, "last_update_success", None),
            "connected": getattr(coordinator, "is_connected", None),
            "update_interval": str(getattr(coordinator, "update_interval", None)),
        }
    return report


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    return build_report(hass, entry)


async def async_get_device_diagnostics(hass: HomeAssistant, entry: ConfigEntry, device) -> dict[str, Any]:
    return build_report(hass, entry)
