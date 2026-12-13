"""Experimental number controls (AC3420/AC3421, issue #24)."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import airmatters_model as am
from .const import DOMAIN
from homeassistant.components.number import NumberEntity, NumberEntityDescription, NumberMode
from homeassistant.const import PERCENTAGE

DESCRIPTIONS = {
    "target_humidity": NumberEntityDescription(
        key="target_humidity_control", translation_key="target_humidity_control", native_min_value=30,
        native_max_value=80, native_step=5, native_unit_of_measurement=PERCENTAGE, mode=NumberMode.BOX,
        entity_category=EntityCategory.CONFIG, entity_registry_enabled_default=False, icon="mdi:water-percent",
    ),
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
            async_add_entities([PhilipsAirplusNumber(coordinator, entry, DESCRIPTIONS[k], k) for k in keys])

    unsub = coordinator.async_add_listener(_try_add)
    entry.async_on_unload(unsub)
    _try_add()


class PhilipsAirplusNumber(CoordinatorEntity, NumberEntity):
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
    def native_value(self):
        value = self._raw()
        return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.set_register(am.CONTROL_REGISTERS[self._key], int(value))
