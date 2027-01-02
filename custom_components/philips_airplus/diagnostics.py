"""Diagnostics for Philips Air+ ("Download diagnostics" on the device or integration page).

The report is meant for bug reports and for adding new models. It contains the cloud type and
model, the setup option, the connection state and the device shadow as key/value pairs.
Account data, device identifiers, tokens, keys, e-mail addresses and network identifiers are
redacted before anything leaves Home Assistant.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import HomeAssistant

from .airmatters_model import CLASSIC_FILTERS
from .redact import clean_mapping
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
    # Issue #44: no register identifiers or values have been reviewed for these devices.
    # Include bounded numeric samples only for these exact pairs.
    for cloud_type, model in (("Babel", "CX7550/01"), ("Trident", "CX3550/01")):
        if (entry.data.get(CONF_DEVICE_TYPE), entry.data.get(CONF_DEVICE_MODEL)) == (cloud_type, model):
            return {
                "samples": getattr(coordinator, "fan_samples", []),
                "cloud_type": cloud_type,
                "model": model,
                "model_supported": False,
                "shadow_available": isinstance(state_source, dict) and bool(state_source),
            }
    shadow = clean_mapping(state_source) if isinstance(state_source, dict) else {}
    known = set()
    for group in ("properties", "ports"):
        values = model_config.get(group)
        if isinstance(values, dict):
            known.update(str(v) for v in values.values() if isinstance(v, str))
    # Classic profile (AC4236): keys used by controls and filter sensors.
    known.update(model_config.get("writable", {}))
    if model_config.get("protocol") == "classic":
        known.update(k for row in CLASSIC_FILTERS for k in row[1:] if k)
    supported = bool(model_config) and not model_config.get("read_only")
    report: dict[str, Any] = {
        "integration_version": _version(),
        "home_assistant_version": HA_VERSION,
        "setup_option": entry.data.get(CONF_AUTH_MODE),
        "cloud_type": entry.data.get(CONF_DEVICE_TYPE),
        "model": entry.data.get(CONF_DEVICE_MODEL),
        "model_supported": supported,
        "model_name": model_config.get("name"),
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
        "coordinator": None,
        "shadow": shadow,
        "shadow_fields_not_in_model_mapping": sorted(k for k in shadow if (known or model_config.get("read_only")) and k not in known),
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
