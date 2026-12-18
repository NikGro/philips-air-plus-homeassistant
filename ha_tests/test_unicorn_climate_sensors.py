"""Temperature and humidity sensors for Unicorn models (PR #28, verified on AC3210/12)."""
from types import SimpleNamespace

from homeassistant.components.sensor import SensorDeviceClass

from custom_components.philips_airplus import airmatters_model, sensor


def test_unicorn_models_expose_humidity_and_temperature():
    for model in ("AC3210/12", "AC3220/10", "AC3420/10"):
        cfg = airmatters_model.model_config(model, "Unicorn")
        assert cfg["properties"]["humidity"] == "D03125"
        assert cfg["properties"]["temperature"] == "D03224"
        assert {"humidity", "temperature"} <= set(cfg["sensors"])


def test_cobra_model_unchanged():
    cfg = airmatters_model.model_config("AC2221/13", "Cobra")
    assert cfg  # still supported


def test_descriptions_use_device_classes():
    d = sensor.ALL_SENSOR_DESCRIPTIONS
    assert d["humidity"].device_class == SensorDeviceClass.HUMIDITY
    assert d["temperature"].device_class == SensorDeviceClass.TEMPERATURE
    assert d["temperature"].native_unit_of_measurement == "\u00b0C"


def _value(key, raw):
    ent = object.__new__(sensor.PhilipsAirplusSensor)
    ent.entity_description = sensor.ALL_SENSOR_DESCRIPTIONS[key]
    ent.coordinator = SimpleNamespace(
        data={"device_state": {"D03125": 41, "D03224": raw}},
        _model_config=airmatters_model.model_config("AC3210/12", "Unicorn"),
    )
    return ent.native_value


def test_temperature_is_scaled_by_ten():
    assert _value("temperature", 236) == 23.6
    assert _value("temperature", 190) == 19.0


def test_humidity_is_not_scaled():
    assert _value("humidity", 0) == 41
