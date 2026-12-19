"""Experimental select controls (AC3420/AC3421, issue #24): target humidity, light and beep."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import airmatters_model as am
from .const import DOMAIN
from homeassistant.components.select import SelectEntity, SelectEntityDescription

OPTIONS = {
    # Issue #24: the device only accepts 40-70 % (30 and 80 end in full-power mode).
    "target_humidity": {str(v): v for v in am.WATER_TARGET_HUMIDITY},
    "light_mode": {"off": 0, "air_quality": 1, "mood_light": 2},
    # Issue #24, beta 7 log: D03137 while D03135 = 2; order as in the app (warm, Morgenrot, kühl, luftig).
    "mood_colour": {"warm": 1, "dawn": 2, "cool": 3, "airy": 4},
    "beep": {"on": 100, "off": 0},
    "light_brightness": {"off": 0, "auto": 101, "low": 115, "bright": 123},
}
DESCRIPTIONS = {
    key: SelectEntityDescription(
        key=f"{key}_control", translation_key=f"{key}_control", options=list(opts),
        entity_category=EntityCategory.CONFIG,
        icon={"light_mode": "mdi:lightbulb-outline", "beep": "mdi:volume-high", "target_humidity": "mdi:water-percent",
              "mood_colour": "mdi:palette"}.get(key, "mdi:brightness-6"),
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
        if keys:
            async_add_entities([PhilipsAirplusSelect(coordinator, entry, DESCRIPTIONS[k], k) for k in keys])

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
    def current_option(self):
        if self._key == "mood_colour" and (self.coordinator.data or {}).get("device_state", {}).get("D03135") != 2:
            return None   # the colour only applies while mood light is on
        raw = self._raw()
        return next((o for o, v in OPTIONS[self._key].items() if v == raw), None)

    async def async_select_option(self, option: str) -> None:
        if self._key == "mood_colour":
            await self.coordinator.set_mood_colour(OPTIONS[self._key][option])
            return
        if self._key == "light_brightness":
            await self.coordinator.set_light_brightness(OPTIONS[self._key][option])
            return
        await self.coordinator.set_register(am.CONTROL_REGISTERS[self._key], OPTIONS[self._key][option])
