"""AC3420/AC3421 expose two raw registers that changed with the refill message (issue #24)."""
import json
import pathlib
from types import SimpleNamespace

from custom_components.philips_airplus import airmatters_model, sensor

FIX = {  # redacted excerpts of the two diagnostics files in issue #24 (same AC3420/10)
    "with_refill_message": {"D0310A": 2, "D03240": -16128, "D03125": 43, "D03224": 249},
    "without_refill_message": {"D0310A": 16, "D03240": 0, "D03125": 43, "D03224": 250},
}


def _value(key, state):
    ent = object.__new__(sensor.PhilipsAirplusSensor)
    ent.entity_description = sensor.ALL_SENSOR_DESCRIPTIONS[key]
    ent.coordinator = SimpleNamespace(
        data={"device_state": state},
        _model_config=airmatters_model.model_config("AC3420/10", "Unicorn"),
    )
    return ent.native_value


def test_only_water_models_get_the_registers():
    for model in ("AC3420/10", "AC3421/13"):
        cfg = airmatters_model.model_config(model, "Unicorn")
        assert {"water_status_a", "water_status_b"} <= set(cfg["sensors"])
    for model in ("AC3210/12", "AC3220/10", "AC3221/13"):
        cfg = airmatters_model.model_config(model, "Unicorn")
        assert "water_status_a" not in cfg["sensors"] and "water_status_a" not in cfg["properties"]


def test_values_follow_the_two_captures():
    w, wo = FIX["with_refill_message"], FIX["without_refill_message"]
    assert (_value("water_status_a", w), _value("water_status_b", w)) == (2, -16128)
    assert (_value("water_status_a", wo), _value("water_status_b", wo)) == (16, 0)


def test_translations_exist():
    base = pathlib.Path(sensor.__file__).parent
    for name in ("strings.json", "translations/en.json", "translations/de.json", "translations/fr.json"):
        ents = json.loads((base / name).read_text())["entity"]["sensor"]
        assert "water_status_a" in ents and "water_status_b" in ents
