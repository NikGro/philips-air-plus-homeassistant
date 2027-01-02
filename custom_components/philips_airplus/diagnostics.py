"""Diagnostics for Philips Air+ ("Download diagnostics" on the device or integration page).

The report is meant for bug reports and for adding new models. It contains the cloud type and
model, the setup option, the connection state and the reviewed fields of the device shadow
(see redact.py). Config entry data and options are not part of the report.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import HomeAssistant

from .airmatters_model import CLASSIC_FILTERS
from .redact import omitted_count, reviewed_fields
from .const import (
    AUTH_MODE_AIRPLUS_CLOUD,
    AUTH_MODE_EMAIL_OTP,
    AUTH_MODE_OAUTH,
    CONF_AUTH_MODE,
    CONF_DEVICE_MODEL,
    CONF_DEVICE_TYPE,
    DOMAIN,
)

_SETUP_OPTIONS = (AUTH_MODE_OAUTH, AUTH_MODE_EMAIL_OTP, AUTH_MODE_AIRPLUS_CLOUD)
# Model such as AC4236/14, cloud type such as Unicorn or AC4236. Anything else is "unknown".
_MODEL = re.compile(r"[A-Z]{2,3}[0-9]{4}(/[0-9]{2})?")
_CLOUD_TYPE = re.compile(r"[A-Z][A-Za-z]{2,19}|[A-Z]{2,3}[0-9]{4}")


def _matching(pattern: re.Pattern, value: Any) -> str | None:
    if value is None:
        return None
    return value if isinstance(value, str) and pattern.fullmatch(value) else "unknown"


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
    shadow = reviewed_fields(state_source)
    setup_option = entry.data.get(CONF_AUTH_MODE)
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
        "setup_option": setup_option if setup_option in _SETUP_OPTIONS else None,
        "cloud_type": _matching(_CLOUD_TYPE, entry.data.get(CONF_DEVICE_TYPE)),
        "model": _matching(_MODEL, entry.data.get(CONF_DEVICE_MODEL)),
        "model_supported": supported,
        "coordinator": None,
        "shadow": shadow,
        "shadow_fields_omitted": omitted_count(state_source),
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
