"""Sensor entities for Philips Air+ integration."""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

try:  # HA >= 2025.x; the old CONCENTRATION_* constant is deprecated (removed in 2027.8)
    from homeassistant.const import UnitOfDensity

    MICROGRAMS_PER_CUBIC_METER = UnitOfDensity.MICROGRAMS_PER_CUBIC_METER
except ImportError:  # older Home Assistant without UnitOfDensity
    MICROGRAMS_PER_CUBIC_METER = "µg/m³"

from . import airmatters_model
from .redact import omitted_count, reviewed_fields, reviewed_value
from .const import DOMAIN
from .coordinator import PhilipsAirplusDataCoordinator

_LOGGER = logging.getLogger(__name__)

# All sensor descriptions, keyed by the sensor key used in models.yaml.
# models.yaml is the single source of truth for which sensors a model exposes.
ALL_SENSOR_DESCRIPTIONS: dict[str, SensorEntityDescription] = {
    "filter_replace_percentage": SensorEntityDescription(
        key="filter_replace_percentage",
        translation_key="filter_replace_percentage",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.POWER_FACTOR,
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:air-filter",
    ),
    "filter_replace_hours_remaining": SensorEntityDescription(
        key="filter_replace_hours_remaining",
        translation_key="filter_replace_hours_remaining",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        icon="mdi:air-filter",
    ),
    "filter_clean_percentage": SensorEntityDescription(
        key="filter_clean_percentage",
        translation_key="filter_clean_percentage",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.POWER_FACTOR,
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:air-filter",
    ),
    "filter_clean_hours_remaining": SensorEntityDescription(
        key="filter_clean_hours_remaining",
        translation_key="filter_clean_hours_remaining",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        icon="mdi:air-filter",
    ),
    "pm25": SensorEntityDescription(
        key="pm25",
        translation_key="pm25",
        device_class=SensorDeviceClass.PM25,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=MICROGRAMS_PER_CUBIC_METER,
        icon="mdi:air-filter",
    ),
    "allergen_index": SensorEntityDescription(
        key="allergen_index",
        translation_key="allergen_index",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:flower-pollen",
    ),
    "fan_level": SensorEntityDescription(
        key="fan_level",
        translation_key="fan_level",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:fan",
    ),
    "humidity": SensorEntityDescription(
        key="humidity",
        translation_key="humidity",
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:water-percent",
    ),
    "temperature": SensorEntityDescription(
        key="temperature",
        translation_key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        icon="mdi:thermometer",
    ),
    # AC3420/AC3421 (issue #24): water tank state from the D03240 bitmask.
    "water_tank": SensorEntityDescription(
        key="water_tank",
        translation_key="water_tank",
        device_class=SensorDeviceClass.ENUM,
        options=["ok", "tank_removed", "empty", "other"],
        icon="mdi:water-alert-outline",
    ),
    # AC3420/AC3421 (issue #24)
    "target_humidity": SensorEntityDescription(
        key="target_humidity", translation_key="target_humidity", device_class=SensorDeviceClass.HUMIDITY,
        native_unit_of_measurement=PERCENTAGE, icon="mdi:water-percent",
    ),
    "wick_hours_total": SensorEntityDescription(
        key="wick_hours_total", translation_key="wick_hours_total", device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS, entity_category=EntityCategory.DIAGNOSTIC,
    ),
    "wick_hours_remaining": SensorEntityDescription(
        key="wick_hours_remaining", translation_key="wick_hours_remaining", device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS, state_class=SensorStateClass.MEASUREMENT,
    ),
    "wick_percentage": SensorEntityDescription(
        key="wick_percentage", translation_key="wick_percentage", native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT, icon="mdi:air-humidifier",
    ),
    "beep": SensorEntityDescription(
        key="beep", translation_key="beep", device_class=SensorDeviceClass.ENUM,
        options=["on", "off", "other"], entity_category=EntityCategory.DIAGNOSTIC, icon="mdi:volume-high",
    ),
    "light_mode": SensorEntityDescription(
        key="light_mode", translation_key="light_mode", device_class=SensorDeviceClass.ENUM,
        options=["off", "air_quality", "mood_light", "other"], icon="mdi:lightbulb-outline",
    ),
    "humidifier_active": SensorEntityDescription(
        key="humidifier_active", translation_key="humidifier_active", entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:help-circle-outline",
    ),
    "filter_prefilter_percentage": SensorEntityDescription(
        key="filter_prefilter_percentage",
        translation_key="filter_prefilter_percentage",
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:air-filter",
    ),
    "filter_prefilter_hours_remaining": SensorEntityDescription(
        key="filter_prefilter_hours_remaining",
        translation_key="filter_prefilter_hours_remaining",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        icon="mdi:air-filter",
    ),
    "filter_hepa_percentage": SensorEntityDescription(
        key="filter_hepa_percentage",
        translation_key="filter_hepa_percentage",
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:air-filter",
    ),
    "filter_hepa_hours_remaining": SensorEntityDescription(
        key="filter_hepa_hours_remaining",
        translation_key="filter_hepa_hours_remaining",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        icon="mdi:air-filter",
    ),
    "filter_carbon_percentage": SensorEntityDescription(
        key="filter_carbon_percentage",
        translation_key="filter_carbon_percentage",
        entity_category=EntityCategory.DIAGNOSTIC,
        native_unit_of_measurement=PERCENTAGE,
        icon="mdi:air-filter",
    ),
    "filter_carbon_hours_remaining": SensorEntityDescription(
        key="filter_carbon_hours_remaining",
        translation_key="filter_carbon_hours_remaining",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        icon="mdi:air-filter",
    ),
    "tvoc": SensorEntityDescription(
        key="tvoc",
        translation_key="tvoc",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:blur",
    ),
    "rssi": SensorEntityDescription(
        key="rssi",
        translation_key="rssi",
        entity_category=EntityCategory.DIAGNOSTIC,
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    ),
    "error_code": SensorEntityDescription(
        key="error_code",
        translation_key="error_code",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:alert-circle-outline",
    ),
    "diag_D0312C": SensorEntityDescription(
        key="diag_D0312C",
        translation_key="diag_d0312c",
        entity_category=EntityCategory.DIAGNOSTIC,
        icon="mdi:help-circle-outline",
    ),
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Philips Air+ sensors.

    Entities are registered lazily: we wait until the coordinator has identified
    the device model (via MQTT Config port or restored from cache).  Once the
    model is known the listener removes itself, except for the classic profile:
    there it stays until every filter slot reports values and has its sensors.
    """
    coordinator: PhilipsAirplusDataCoordinator = hass.data[DOMAIN][entry.entry_id]

    _added_for: str | None = None
    _pending_filters: list[str] = []
    unsub_ref: list = [None]

    def _fitted(keys: list[str]) -> list[str]:
        # Classic profile: a filter slot reports values once fitted (a free slot reports 65535 / type "none").
        fitted = (coordinator.data or {}).get("filter_info", {})
        return [key for key in keys if f"{key.split('_')[1]}_hours_total" in fitted]

    def _try_add() -> None:
        nonlocal _added_for, _pending_filters
        model_name = coordinator._model_config.get("name")
        if not model_name:
            return
        if _added_for == model_name:
            ready = _fitted(_pending_filters)
            if ready:
                _pending_filters = [key for key in _pending_filters if key not in ready]
                async_add_entities([PhilipsAirplusSensor(coordinator, entry, ALL_SENSOR_DESCRIPTIONS[key])
                                    for key in ready])
                if not _pending_filters and unsub_ref[0]:
                    unsub_ref[0]()
                    unsub_ref[0] = None
            return

        sensor_keys: list[str] = coordinator._model_config.get("sensors", [])
        if coordinator._model_config.get("protocol") == "classic":
            filters = [key for key in sensor_keys if key.startswith("filter_")]
            ready = _fitted(filters)
            _pending_filters = [key for key in filters if key not in ready]
            sensor_keys = [key for key in sensor_keys if key not in _pending_filters]
        entities = [
            PhilipsAirplusSensor(coordinator, entry, ALL_SENSOR_DESCRIPTIONS[key])
            for key in sensor_keys
            if key in ALL_SENSOR_DESCRIPTIONS
        ]
        for key in sensor_keys:
            if key not in ALL_SENSOR_DESCRIPTIONS:
                _LOGGER.warning("Sensor key '%s' in models.yaml has no description, skipping", key)

        if coordinator._model_config.get("read_only"):
            entities.append(PhilipsAirplusRawStateSensor(coordinator, entry))

        _added_for = model_name
        if entities:
            _LOGGER.debug("Adding %d sensor(s) for model %s", len(entities), model_name)
            async_add_entities(entities)

        # Unsubscribe once the model is identified and every filter slot has its sensors
        if not _pending_filters and unsub_ref[0]:
            unsub_ref[0]()
            unsub_ref[0] = None

    unsub_ref[0] = coordinator.async_add_listener(_try_add)
    entry.async_on_unload(lambda: unsub_ref[0]() if unsub_ref[0] else None)
    _try_add()  # Immediate attempt in case model is already known from cache


class PhilipsAirplusRawStateSensor(CoordinatorEntity, SensorEntity):
    """Reported cloud shadow of a model without a mapping.

    The state is the number of reported keys. The attributes hold the reviewed
    fields (see redact.py) and the number of omitted ones.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "raw_state"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:code-json"
    # The shadow can be large and last_update changes on every poll; keep both out of the recorder.
    _unrecorded_attributes = frozenset({"reported", "last_update"})

    def __init__(self, coordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.data['device_uuid']}_raw_state"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.data["device_uuid"])},
            "name": entry.data["device_name"],
            "manufacturer": "Philips",
            "model": coordinator._model_config.get("name"),
        }

    @property
    def available(self) -> bool:
        # Stay visible while the cloud answers, even if the shadow is empty.
        return bool(self.coordinator.last_update_success or self.coordinator.data)

    @property
    def native_value(self) -> Optional[int]:
        if not self.coordinator.data:
            return None
        return len(self.coordinator.data.get("device_state") or {})

    @property
    def extra_state_attributes(self) -> dict:
        data = self.coordinator.data or {}
        last = data.get("last_update")
        return {
            "connected": self.coordinator.is_connected,
            "last_update": last.isoformat() if last else None,
            "reported": dict(sorted(reviewed_fields(data.get("device_state")).items())),
            "omitted_fields": omitted_count(data.get("device_state")),
        }

    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()


class PhilipsAirplusSensor(CoordinatorEntity, SensorEntity):
    """Representation of a Philips Air+ sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: PhilipsAirplusDataCoordinator,
        entry: ConfigEntry,
        description: SensorEntityDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self.entry = entry
        self.entity_description = description

        self._attr_unique_id = f"{entry.data['device_uuid']}_{description.key}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.data["device_uuid"])},
            "name": entry.data["device_name"],
            "manufacturer": "Philips",
            "model": coordinator._model_config.get("name"),
        }

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return self.coordinator.is_connected

    @property
    def native_value(self) -> Optional[str | int | float]:
        """Return the native value of the sensor."""
        if not self.coordinator.data:
            return None

        key = self.entity_description.key

        # Filter sensors: value comes from computed filter_info dict
        if key == "wick_percentage":
            return airmatters_model.filter_info(self.coordinator.data.get("device_state", {})).get("wick_percentage")
        if key.startswith("filter_"):
            filter_info = self.coordinator.data.get("filter_info", {})
            return filter_info.get(key.replace("filter_", "", 1))

        # All other sensors: look up raw property ID from model config
        device_state = self.coordinator.data.get("device_state", {})
        raw_id = self.coordinator._model_config.get("properties", {}).get(key)
        if raw_id is not None:
            val = device_state.get(raw_id)
            if key == "error_code":
                # The meaning of these codes is not known, so the code is shown as hex.
                return f"0x{val:04X}" if isinstance(val, int) and not isinstance(val, bool) else None
            if key == "temperature" and isinstance(val, (int, float)):
                return round(val / 10, 1)
            if key == "water_tank":
                return airmatters_model.water_tank_state(val, self.coordinator._model_config.get("tank_states"))
            if key == "light_mode":
                return airmatters_model.light_mode_state(val)
            if key == "beep":
                return airmatters_model.beep_state(val)
            return val

        return None

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        self.async_write_ha_state()

    @property
    def extra_state_attributes(self) -> dict:
        """Return additional state attributes."""
        key = self.entity_description.key
        if key == "water_tank" and self.coordinator.data:
            raw_id = self.coordinator._model_config.get("properties", {}).get("water_tank")
            raw = self.coordinator.data.get("device_state", {}).get(raw_id)
            return {"raw_value": None if raw is None else reviewed_value(raw_id, raw)}
        if key == "error_code" and self.coordinator.data:
            raw_id = self.coordinator._model_config.get("properties", {}).get(key)
            raw = self.coordinator.data.get("device_state", {}).get(raw_id)
            return {"raw_value": reviewed_value(raw_id, raw)} if raw is not None else {}
        if not key.startswith("filter_") or not self.coordinator.data:
            return {}

        filter_info = self.coordinator.data.get("filter_info", {})
        kind = key[len("filter_"):-len("_percentage")]
        if key.endswith("_percentage") and f"{kind}_hours_total" in filter_info:
            attrs = {"total_hours": filter_info[f"{kind}_hours_total"]}
            if f"{kind}_type" in filter_info:
                type_key = {"hepa": "fltt1", "carbon": "fltt2"}.get(kind)
                attrs["filter_type"] = reviewed_value(type_key, filter_info[f"{kind}_type"])
            return attrs
        return {}
