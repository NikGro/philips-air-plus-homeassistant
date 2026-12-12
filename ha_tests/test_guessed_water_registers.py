"""Alpha: unconfirmed raw registers for AC3420/AC3421 (issue #24). Only water models get them."""
import json
import pathlib
from types import SimpleNamespace

from custom_components.philips_airplus import airmatters_model, sensor

STATE = {"D0311F": 1, "D03128": 50, "D03130": 100, "D03135": 0, "D0313B": 20, "D05212": 2400, "D05213": 2331}


def _value(key, model="AC3420/10"):
    ent = object.__new__(sensor.PhilipsAirplusSensor)
    ent.entity_description = sensor.ALL_SENSOR_DESCRIPTIONS[key]
    ent.coordinator = SimpleNamespace(data={"device_state": STATE}, _model_config=airmatters_model.model_config(model, "Unicorn"))
    return ent.native_value


def test_values_are_shown_raw():
    for key, (reg,) in airmatters_model.GUESSED_WATER_REGISTERS.items():
        assert _value(key) == STATE[reg]
        assert sensor.ALL_SENSOR_DESCRIPTIONS[key].entity_category.value == "diagnostic"


def test_other_models_do_not_get_them():
    for model in ("AC3210/12", "AC3220/10", "AC3221/13"):
        cfg = airmatters_model.model_config(model, "Unicorn")
        assert not set(airmatters_model.GUESSED_WATER_REGISTERS) & set(cfg["sensors"])


def test_translations_exist():
    base = pathlib.Path(sensor.__file__).parent
    for name in ("strings.json", "translations/en.json", "translations/de.json", "translations/fr.json"):
        ents = json.loads((base / name).read_text())["entity"]["sensor"]
        assert set(airmatters_model.GUESSED_WATER_REGISTERS) <= set(ents)
