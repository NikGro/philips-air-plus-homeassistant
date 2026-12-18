"""AC3420/AC3421 water tank state from D03240 (issue #24; captures of two AC3420/10)."""
import json
import pathlib
from types import SimpleNamespace

from homeassistant.components.sensor import SensorDeviceClass

from custom_components.philips_airplus import airmatters_model, sensor


def test_mapping_of_observed_values():
    f = airmatters_model.water_tank_state
    assert f(0) == "ok"
    assert f(-32768) == "tank_removed"
    assert f(-16128) == "empty"
    assert f(0xC100) == "empty" and f(0x8000) == "tank_removed"
    assert f(4) == "other"
    assert f(None) is None and f("x") is None and f(True) is None


def _entity(model, state):
    ent = object.__new__(sensor.PhilipsAirplusSensor)
    ent.entity_description = sensor.ALL_SENSOR_DESCRIPTIONS["water_tank"]
    ent.coordinator = SimpleNamespace(
        data={"device_state": state},
        _model_config=airmatters_model.model_config(model, "Unicorn"),
    )
    return ent


def test_sensor_values_and_raw_attribute():
    for raw, expected in ((0, "ok"), (-32768, "tank_removed"), (-16128, "empty")):
        ent = _entity("AC3420/10", {"D03240": raw})
        assert ent.native_value == expected
        assert ent.extra_state_attributes == {"raw_value": raw}
    assert sensor.ALL_SENSOR_DESCRIPTIONS["water_tank"].device_class == SensorDeviceClass.ENUM


def test_only_water_models_get_the_sensor():
    for model in ("AC3420/10", "AC3421/13"):
        assert "water_tank" in airmatters_model.model_config(model, "Unicorn")["sensors"]
    for model in ("AC3210/12", "AC3220/10", "AC3221/13"):
        assert "water_tank" not in airmatters_model.model_config(model, "Unicorn")["sensors"]


def test_enum_options_match_translations():
    base = pathlib.Path(sensor.__file__).parent
    opts = set(sensor.ALL_SENSOR_DESCRIPTIONS["water_tank"].options)
    for name in ("strings.json", "translations/en.json", "translations/de.json", "translations/fr.json"):
        ent = json.loads((base / name).read_text())["entity"]["sensor"]["water_tank"]
        assert set(ent["state"]) == opts
