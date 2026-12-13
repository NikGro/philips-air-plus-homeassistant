"""AC3420/AC3421 entities confirmed by the reporter in issue #24 (values from the two units' diagnostics)."""
import json
import pathlib
from types import SimpleNamespace

from custom_components.philips_airplus import airmatters_model as am, sensor

STATE = {"D03128": 50, "D05212": 2400, "D05213": 2320, "D03130": 100, "D03135": 2, "D0311F": 1, "D03224": 201, "D0313B": 20}


def _v(key, model="AC3420/10", state=STATE):
    ent = object.__new__(sensor.PhilipsAirplusSensor)
    ent.entity_description = sensor.ALL_SENSOR_DESCRIPTIONS[key]
    ent.coordinator = SimpleNamespace(data={"device_state": state}, _model_config=am.model_config(model, "Unicorn"))
    return ent.native_value


def test_values():
    assert _v("target_humidity") == 50 and _v("wick_hours_total") == 2400 and _v("wick_hours_remaining") == 2320
    assert _v("wick_percentage") == 96.7
    assert _v("light_mode") == "mood_light" and _v("beep") == "on" and _v("humidifier_active") == 1
    assert _v("temperature") == 20.1  # the real temperature; D0313B (always 20) is not exposed


def test_mappings():
    assert [am.light_mode_state(x) for x in (0, 1, 2, 5, None)] == ["off", "air_quality", "mood_light", "other", None]
    assert [am.beep_state(x) for x in (100, 0, 50, None)] == ["on", "off", "other", None]


def test_registers_only_on_water_models_and_no_stale_ones():
    names = set(am.WATER_REGISTERS) | {"wick_percentage"}
    for m in ("AC3420/10", "AC3421/13"):
        cfg = am.model_config(m, "Unicorn")
        assert names <= set(cfg["sensors"])
        assert "D0313B" not in cfg["properties"].values()
    for m in ("AC3210/12", "AC3220/10", "AC3221/13"):
        assert not names & set(am.model_config(m, "Unicorn")["sensors"])


def test_translations():
    base = pathlib.Path(sensor.__file__).parent
    keys = set(am.WATER_REGISTERS) | {"wick_percentage"}
    for n in ("strings.json", "translations/en.json", "translations/de.json", "translations/fr.json"):
        e = json.loads((base / n).read_text())["entity"]["sensor"]
        assert keys <= set(e) and not [k for k in e if k.startswith(("guess_", "water_status"))]
        for k in ("beep", "light_mode"):
            assert set(e[k]["state"]) == set(sensor.ALL_SENSOR_DESCRIPTIONS[k].options)
