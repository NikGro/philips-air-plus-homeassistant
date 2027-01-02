"""Philips Series 5000 humidifier HU5710/00, cloud type Stargazer (issue #36; reporter's own device logs)."""
import asyncio
import json
import pathlib
from types import SimpleNamespace
from unittest import mock

import pytest

from custom_components.philips_airplus import airmatters_model as am, sensor
from custom_components.philips_airplus.airmatters import AirCloudError

FIXTURES = json.loads((pathlib.Path(__file__).parent / "stargazer_states.json").read_text())


def test_model_accepted_only_as_a_pair():
    cfg = am.model_config("HU5710/00", "Stargazer")
    assert cfg["name"] == "Philips Humidifier 5000 Series (HU5710/00)"
    assert am.model_config("HU5710/00", "Unicorn") == {}
    assert am.model_config("AC3210/12", "Stargazer") == {}
    assert am.model_config("HU5710/00", "") == {} and am.model_config(None, "Stargazer") == {}


def test_modes_are_the_observed_ones_only():
    modes = am.model_config("HU5710/00", "Stargazer")["modes"]
    assert modes == {"Auto": 0, "Sleep": 17, "Medium": 19, "High": 65}   # Low (18) not seen in any log yet


def test_no_air_quality_sensors_and_no_controls():
    cfg = am.model_config("HU5710/00", "Stargazer")
    assert not {"pm25", "allergen_index"} & set(cfg["sensors"])
    assert {"water_tank", "humidity", "temperature", "target_humidity", "fan_level"} <= set(cfg["sensors"])
    assert "controls" not in cfg          # writes beyond power/mode are not verified from Home Assistant


@pytest.mark.parametrize("name,expected", [("tank_normal", "ok"), ("tank_empty", "empty"), ("tank_removed", "tank_removed")])
def test_tank_state_from_reporter_logs(name, expected):
    cfg = am.model_config("HU5710/00", "Stargazer")
    raw = FIXTURES[name]["D03240"]
    ent = object.__new__(sensor.PhilipsAirplusSensor)
    ent.entity_description = sensor.ALL_SENSOR_DESCRIPTIONS["water_tank"]
    ent.coordinator = SimpleNamespace(data={"device_state": FIXTURES[name]}, _model_config=cfg)
    assert ent.native_value == expected
    assert ent.extra_state_attributes == {"raw_value": raw}


def test_raw_values_of_the_logs():
    assert FIXTURES["tank_empty"]["D03240"] == -16128 and FIXTURES["tank_removed"]["D03240"] == -15360
    assert -15360 & 0xFFFF == 0xC400


def test_water_models_keep_their_own_tank_values():
    f = am.water_tank_state
    assert f(-32768) == "tank_removed" and f(-16128) == "empty"
    assert f(-15360) == "other"           # 0xC400 only counts as removed for the Stargazer


def test_mode_values_in_logs_match_model():
    modes = am.model_config("HU5710/00", "Stargazer")["modes"]
    for name, mode in (("mode_sleep", "Sleep"), ("mode_medium", "Medium"), ("mode_high", "High"), ("mode_auto_60", "Auto")):
        assert FIXTURES[name]["D0310C"] == modes[mode]


def _transport(extra=()):
    from custom_components.philips_airplus import airmatters_mqtt as m
    obj = object.__new__(m.AirCloudMQTT)
    obj._request = mock.AsyncMock(return_value={})
    obj._extra_modes = tuple(extra)
    return obj


def test_high_mode_only_allowed_for_stargazer():
    t = _transport(am.model_config("HU5710/00", "Stargazer")["extra_modes"])
    asyncio.run(t.update({"D0310C": 65}))
    t._request.assert_awaited_once_with("update", {"D0310C": 65})
    t = _transport(am.model_config("AC3420/10", "Unicorn").get("extra_modes", ()))
    with pytest.raises(AirCloudError):
        asyncio.run(t.update({"D0310C": 65}))
    t._request.assert_not_awaited()


def test_humidity_range_for_water_models():
    t = _transport()
    for v in (40, 50, 60, 70):
        asyncio.run(t.update({"D03128": v}))
    for v in (30, 80, 45, True, 50.0):
        with pytest.raises(AirCloudError):
            asyncio.run(t.update({"D03128": v}))


@pytest.mark.parametrize("capture,key,value", [
    ("tank_normal", "stargazer_light", "off"),
    ("light_humidity", "stargazer_light", "humidity"),
    ("light_warm", "stargazer_light", "warm"),
    ("light_dawn", "stargazer_light", "dawn"),
    ("light_cool", "stargazer_light", "cool"),
    ("light_airy", "stargazer_light", "airy"),
    ("timer_1h", "stargazer_light", "off"),  # stale ambience code
    ("tank_normal", "stargazer_brightness", "off"),
    ("brightness_low", "stargazer_brightness", "low"),
    ("light_airy", "stargazer_brightness", "high"),
    ("beep_off", "beep", "off"),
    ("timer_6h", "beep", "on"),
    ("tank_normal", "stargazer_timer_remaining", 0),
    ("timer_1h", "stargazer_timer_remaining", 60),
    ("timer_6h", "stargazer_timer_remaining", 360),
    ("beep_off", "stargazer_timer_remaining", 359),
])
def test_read_only_settings(capture, key, value):
    cfg = am.model_config("HU5710/00", "Stargazer")
    assert key in cfg["sensors"]
    if key.startswith("stargazer_"):
        assert key not in am.model_config("AC3420/10", "Unicorn")["sensors"]
    ent = object.__new__(sensor.PhilipsAirplusSensor)
    ent.entity_description = sensor.ALL_SENSOR_DESCRIPTIONS[key]
    ent.coordinator = SimpleNamespace(data={"device_state": FIXTURES[capture]}, _model_config=cfg)
    assert ent.native_value == value
