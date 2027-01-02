"""Experimental select controls (AC3420/AC3421, issue #24): target humidity, fan mode/speed, light and beep."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import airmatters_model as am
from .redact import OMITTED, reviewed_value
from .const import DOMAIN
from homeassistant.components.select import SelectEntity, SelectEntityDescription

# Issue #24, beta 7 + beta 8 logs: mood light colour is D03137 while D03135 = 2 (app order warm, Morgenrot, kühl, luftig).
MOOD_COLOURS = {"warm": 1, "dawn": 2, "cool": 3, "airy": 4}
# Issue #24, beta 8 log (app writes to D0310C): Auto+ 0, sleep 17, medium 19, turbo 18; manual speed 1-5.
FAN_MODES = {"auto": "Auto", "sleep": "Sleep", "medium": "Medium", "turbo": "Turbo"}
FAN_SPEEDS = {str(n): f"Speed{n}" for n in range(1, 6)}

OPTIONS = {
    # Issue #24: the device only accepts 40-70 % (30 and 80 end in full-power mode).
    "target_humidity": {str(v): v for v in am.WATER_TARGET_HUMIDITY},
    "fan_mode": FAN_MODES,
    "fan_speed": FAN_SPEEDS,
    # One list like the app's "Leuchtmodi": off, air quality, or mood light in one of four colours.
    "light_mode": {"off": 0, "air_quality": 1, **{c: ("mood", n) for c, n in MOOD_COLOURS.items()}},
    "beep": {"on": 100, "off": 0},
    "light_brightness": {"off": 0, "auto": 101, "low": 115, "bright": 123},
}
DESCRIPTIONS = {
    key: SelectEntityDescription(
        key=f"{key}_control", translation_key=f"{key}_control", options=list(opts),
        entity_category=EntityCategory.CONFIG,
        icon={"light_mode": "mdi:lightbulb-outline", "beep": "mdi:volume-high", "target_humidity": "mdi:water-percent",
              "fan_mode": "mdi:fan-auto", "fan_speed": "mdi:fan"}.get(key, "mdi:brightness-6"),
    )
    for key, opts in OPTIONS.items()
}


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    added: list[str | None] = [None]

    def _try_add() -> None:
        name = coordinator._model_config.get("name")
        if not name or added[0] == name:
            return
        added[0] = name
        keys = [k for k in coordinator._model_config.get("controls", []) if k in DESCRIPTIONS]
        entities = [PhilipsAirplusSelect(coordinator, entry, DESCRIPTIONS[k], k) for k in keys]
        # Profiles with classic keys (AC4236) declare their selects in the model config.
        entities += [PhilipsAirplusProfileSelect(coordinator, entry, k, spec)
                     for k, spec in coordinator._model_config.get("selects", {}).items()]
        if entities:
            async_add_entities(entities)

    unsub = coordinator.async_add_listener(_try_add)
    entry.async_on_unload(unsub)
    _try_add()


class PhilipsAirplusSelect(CoordinatorEntity, SelectEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, entry, description, key) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._key = key
        self._attr_unique_id = f"{entry.data['device_uuid']}_{description.key}"
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.data["device_uuid"])}, "name": entry.data["device_name"],
                                  "manufacturer": "Philips", "model": coordinator._model_config.get("name")}

    @property
    def available(self) -> bool:
        return self.coordinator.is_connected

    def _raw(self):
        return (self.coordinator.data or {}).get("device_state", {}).get(am.CONTROL_REGISTERS[self._key])

    @property
    def options(self) -> list[str]:
        options = self.entity_description.options
        if self._key in ("fan_mode", "fan_speed"):
            status = self.current_option
            if status and status not in options:
                return [status, *options]
        return options

    @property
    def current_option(self):
        state = (self.coordinator.data or {}).get("device_state", {})
        if self._key in ("fan_mode", "fan_speed"):
            modes = self.coordinator._model_config.get("modes", {})
            raw = state.get("D0310C")
            if raw is None or isinstance(raw, bool):
                return None
            for option, name in OPTIONS[self._key].items():
                if modes.get(name) == raw:
                    return option
            other = FAN_SPEEDS if self._key == "fan_mode" else FAN_MODES
            if any(modes.get(name) == raw for name in other.values()):
                return "manual" if self._key == "fan_mode" else "auto"
            return None
        if self._key == "light_mode":
            mode = state.get("D03135")
            if mode == 2:
                return next((c for c, n in MOOD_COLOURS.items() if n == state.get("D03137")), None)
            return {0: "off", 1: "air_quality"}.get(mode) if not isinstance(mode, bool) else None
        raw = self._raw()
        return next((o for o, v in OPTIONS[self._key].items() if v == raw), None)

    async def async_select_option(self, option: str) -> None:
        # Derived status labels never issue a command, even after a state change.
        if (self._key, option) in (("fan_mode", "manual"), ("fan_speed", "auto")):
            return
        value = OPTIONS[self._key][option]
        if self._key in ("fan_mode", "fan_speed"):
            await self.coordinator.set_mode(value)   # verified D0310C path, validated against the model's modes
            return
        if self._key == "light_mode" and isinstance(value, tuple):
            await self.coordinator.set_mood_colour(value[1])   # writes D03135 = 2 with D03137, like the app
            return
        if self._key == "light_brightness":
            await self.coordinator.set_light_brightness(value)
            return
        await self.coordinator.set_register(am.CONTROL_REGISTERS[self._key], value)


class PhilipsAirplusProfileSelect(CoordinatorEntity, SelectEntity):
    """Select backed by one shadow key and an option map from the model profile."""

    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, coordinator, entry, key, spec) -> None:
        super().__init__(coordinator)
        self._key, self._raw_key = key, spec["key"]
        # Keyed by str so a value reported as "100" or 2 still matches an int or str key.
        self._map = {str(raw): option for raw, option in spec["options"].items()}
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.data['device_uuid']}_{key}"
        self._attr_options = list(self._map.values())
        self._attr_icon = spec.get("icon")
        self._attr_device_info = {"identifiers": {(DOMAIN, entry.data["device_uuid"])}, "name": entry.data["device_name"],
                                  "manufacturer": "Philips", "model": coordinator._model_config.get("name")}

    @property
    def available(self) -> bool:
        return self.coordinator.is_connected

    def _raw(self):
        """Reported value, or None if it is neither an option nor a reviewed value."""
        raw = (self.coordinator.data or {}).get("device_state", {}).get(self._raw_key)
        if raw is None or isinstance(raw, bool):
            return None
        return raw if str(raw) in self._map or reviewed_value(self._raw_key, raw) != OMITTED else None

    @property
    def options(self) -> list[str]:
        # A value set elsewhere (e.g. in the app) is listed so the current state stays visible.
        raw = self._raw()
        if raw is not None and str(raw) not in self._map:
            return [str(raw), *self._attr_options]
        return self._attr_options

    @property
    def current_option(self):
        raw = self._raw()
        return None if raw is None else self._map.get(str(raw), str(raw))

    @property
    def extra_state_attributes(self) -> dict:
        return {"raw_value": self._raw()}

    async def async_select_option(self, option: str) -> None:
        if option not in self._attr_options:
            return  # an extra listed value is never written back
        await self.coordinator.set_property(self._key, option)
