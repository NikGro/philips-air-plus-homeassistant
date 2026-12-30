"""Redaction of shadow data for diagnostics, the raw data sensor and debug logs.

Identifier keys are replaced whatever their value. MAC, IPv4, e-mail and UUID values are
replaced under any key.
"""
from __future__ import annotations

import re
from typing import Any

# Shadow/state keys that must never be shown, whatever their value.
_SENSITIVE_KEY = re.compile(
    r"token|secret|serial|mac|ssid|bssid|password|passwd|device.?id|product.?id|client.?id|enduser|uuid|e-?mail|"
    r"^ip$|ip.?addr|^name$|^key$|signature|wifi|cert|auth|^D01S0[3D]$",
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


def clean_value(value: Any) -> Any:
    if isinstance(value, (bool, int, float)) or value is None:
        return value
    if isinstance(value, str):
        if _SENSITIVE_VALUE.search(value):
            return REDACTED
        return value[:_MAX_VALUE_LENGTH]
    if isinstance(value, (list, tuple)):
        return [clean_value(item) for item in value[:50]]
    if isinstance(value, dict):
        return clean_mapping(value)
    return type(value).__name__


def clean_mapping(mapping: dict) -> dict:
    out: dict[str, Any] = {}
    for key, value in mapping.items():
        key = str(key)
        out[key] = REDACTED if _SENSITIVE_KEY.search(key) else clean_value(value)
    return out
