"""Experimental controls for AC3420/AC3421 (issue #24): write whitelist, value checks, model gating."""
import asyncio
import json
import pathlib
from unittest import mock

import pytest

from custom_components.philips_airplus import airmatters_model as am, select
from custom_components.philips_airplus.airmatters import AirCloudError


def _transport():
    from custom_components.philips_airplus import airmatters_mqtt as m
    obj = object.__new__(m.AirCloudMQTT)
    obj._request = mock.AsyncMock(return_value={})
    return obj


@pytest.mark.parametrize("desired", [{"D03128": 40}, {"D03128": 50}, {"D03128": 60}, {"D03128": 70}, {"D03130": 0}, {"D03130": 100}, {"D03135": 2}, {"D03102": 1}, {"D03104": 101, "D03105": 101}, {"D03104": 0, "D03105": 0}, {"D03104": 123, "D03105": 123},
                                     {"D03135": 2, "D03137": 1}, {"D03135": 2, "D03137": 4}])
def test_allowed_writes(desired):
    t = _transport()
    asyncio.run(t.update(desired))
    t._request.assert_awaited_once_with("update", desired)


@pytest.mark.parametrize("desired", [{"D03128": 10}, {"D03128": 30}, {"D03128": 80}, {"D03128": 90}, {"D03128": 35}, {"D03128": 45}, {"D03128": 55}, {"D03128": 85}, {"D03128": 50.0}, {"D03128": True},
                                     {"D03130": 50}, {"D03135": 3}, {"D03135": "1"}, {"D03240": 0}, {"D0311F": 1}, {}, {"D03104": 101}, {"D03105": 115}, {"D03104": 101, "D03105": 115}, {"D03104": 50, "D03105": 50},
                                     {"D03137": 1}, {"D03135": 1, "D03137": 1}, {"D03135": 2, "D03137": 0}, {"D03135": 2, "D03137": 5}, {"D03135": 2, "D03137": True}])
def test_rejected_writes(desired):
    t = _transport()
    with pytest.raises(AirCloudError):
        asyncio.run(t.update(desired))
    t._request.assert_not_awaited()


def test_controls_only_on_water_models():
    for m in ("AC3420/10", "AC3421/13"):
        assert am.model_config(m, "Unicorn")["controls"] == ["target_humidity", "fan_mode", "fan_speed", "light_mode", "beep", "light_brightness"]
    for m in ("AC3210/12", "AC3220/10", "AC3221/13", "AC2221/13", "AC0950/10"):
        t = "Cobra" if m.startswith("AC2221") else "Unicorn"
        assert "controls" not in am.model_config(m, t)


def test_option_values_match_sensor_mappings():
    for k, v in select.OPTIONS["beep"].items():
        assert am.beep_state(v) == k
    # Off and air quality keep their raw values; the four colours all mean mood light (2) on the sensor.
    assert am.light_mode_state(select.OPTIONS["light_mode"]["off"]) == "off"
    assert am.light_mode_state(select.OPTIONS["light_mode"]["air_quality"]) == "air_quality"


def test_target_humidity_is_a_dropdown_and_translated():
    # Issue #24 (beta 7 test): a dropdown with the four values the device accepts.
    assert select.OPTIONS["target_humidity"] == {"40": 40, "50": 50, "60": 60, "70": 70}
    assert tuple(select.OPTIONS["target_humidity"].values()) == am.WATER_TARGET_HUMIDITY
    assert all(d.entity_registry_enabled_default for d in select.DESCRIPTIONS.values())
    base = pathlib.Path(select.__file__).parent
    assert not (base / "number.py").exists()
    for n in ("strings.json", "translations/en.json", "translations/de.json", "translations/fr.json"):
        e = json.loads((base / n).read_text())["entity"]
        assert "number" not in e
        assert set(e["select"]["target_humidity_control"]["state"]) == {"40", "50", "60", "70"}
        assert "mood_colour_control" not in e["select"]
        assert set(e["select"]["fan_mode_control"]["state"]) == {"auto", "sleep", "medium", "turbo", "manual"}
        assert set(e["select"]["fan_speed_control"]["state"]) == {"1", "2", "3", "4", "5", "auto"}
        assert set(e["select"]["beep_control"]["state"]) == {"on", "off"}
        assert set(e["select"]["light_mode_control"]["state"]) == {"off", "air_quality", "warm", "dawn", "cool", "airy"}


def test_light_mode_is_one_dropdown_like_the_app():
    # Issue #24, beta 8 test: the app has one "Leuchtmodi" list; colours confirmed by HA writes in the beta 8 log.
    assert list(select.OPTIONS["light_mode"]) == ["off", "air_quality", "warm", "dawn", "cool", "airy"]
    assert select.MOOD_COLOURS == {"warm": 1, "dawn": 2, "cool": 3, "airy": 4}
    assert "mood_colour" not in select.OPTIONS


def test_fan_dropdowns_match_the_beta8_log():
    # Beta 8 log (app writes to D0310C): Auto+ 0, sleep 17, medium 19, turbo 18, manual speed 1-5.
    assert select.FAN_MODES == {"auto": "Auto", "sleep": "Sleep", "medium": "Medium", "turbo": "Turbo"}
    assert select.FAN_SPEEDS == {"1": "Speed1", "2": "Speed2", "3": "Speed3", "4": "Speed4", "5": "Speed5"}
    modes = am.model_config("AC3420/10", "Unicorn")["modes"]
    assert [modes[v] for v in select.FAN_MODES.values()] == [0, 17, 19, 18]
    assert [modes[v] for v in select.FAN_SPEEDS.values()] == [1, 2, 3, 4, 5]


def _entity(key, state):
    from types import SimpleNamespace
    ent = object.__new__(select.PhilipsAirplusSelect)
    ent._key = key
    ent.entity_description = select.DESCRIPTIONS[key]
    ent.coordinator = SimpleNamespace(data={"device_state": state}, set_mood_colour=mock.AsyncMock(),
                                      set_register=mock.AsyncMock(), set_light_brightness=mock.AsyncMock(),
                                      set_mode=mock.AsyncMock(), _model_config=am.model_config("AC3420/10", "Unicorn"))
    return ent


@pytest.mark.parametrize("option,colour", [("warm", 1), ("dawn", 2), ("cool", 3), ("airy", 4)])
def test_light_mode_colour_writes_mode_and_colour_together(option, colour):
    ent = _entity("light_mode", {"D03135": 1, "D03137": 1})
    asyncio.run(ent.async_select_option(option))
    ent.coordinator.set_mood_colour.assert_awaited_once_with(colour)
    ent.coordinator.set_register.assert_not_awaited()


@pytest.mark.parametrize("option,raw", [("off", 0), ("air_quality", 1)])
def test_light_mode_off_and_air_quality(option, raw):
    ent = _entity("light_mode", {"D03135": 2, "D03137": 1})
    asyncio.run(ent.async_select_option(option))
    ent.coordinator.set_register.assert_awaited_once_with("D03135", raw)
    ent.coordinator.set_mood_colour.assert_not_awaited()


@pytest.mark.parametrize("state,expected", [({"D03135": 0, "D03137": 2}, "off"), ({"D03135": 1, "D03137": 2}, "air_quality"),
                                            ({"D03135": 2, "D03137": 1}, "warm"), ({"D03135": 2, "D03137": 4}, "airy"),
                                            ({"D03135": 2, "D03137": 9}, None), ({"D03135": 2}, None), ({"D03135": 7}, None)])
def test_light_mode_state(state, expected):
    assert _entity("light_mode", state).current_option == expected


@pytest.mark.parametrize("raw,mode,speed", [(0, "auto", "auto"), (17, "sleep", "auto"), (19, "medium", "auto"), (18, "turbo", "auto"),
                                            *((n, "manual", str(n)) for n in range(1, 6)),
                                            (99, None, None), (False, None, None), (None, None, None)])
def test_fan_mode_and_speed_state_from_D0310C(raw, mode, speed):
    state = {} if raw is None else {"D0310C": raw}
    assert _entity("fan_mode", state).current_option == mode
    assert _entity("fan_speed", state).current_option == speed


def test_fan_selects_write_through_set_mode():
    ent = _entity("fan_mode", {"D0310C": 3})
    asyncio.run(ent.async_select_option("turbo"))
    ent.coordinator.set_mode.assert_awaited_once_with("Turbo")
    ent = _entity("fan_speed", {"D0310C": 0})
    asyncio.run(ent.async_select_option("5"))
    ent.coordinator.set_mode.assert_awaited_once_with("Speed5")
    ent.coordinator.set_register.assert_not_awaited()


def test_target_humidity_select_state_and_write():
    ent = _entity("target_humidity", {"D03128": 60})
    assert ent.current_option == "60"
    assert _entity("target_humidity", {"D03128": 45}).current_option is None
    asyncio.run(ent.async_select_option("40"))
    ent.coordinator.set_register.assert_awaited_once_with("D03128", 40)


def test_coordinator_mood_colour_command():
    from custom_components.philips_airplus.airmatters_coordinator import AirCloudCoordinator
    c = object.__new__(AirCloudCoordinator)
    c._command = mock.AsyncMock()
    asyncio.run(c.set_mood_colour(3))
    c._command.assert_awaited_once_with({"D03135": 2, "D03137": 3})


def test_brightness_values_and_register():
    assert select.OPTIONS["light_brightness"] == {"off": 0, "auto": 101, "low": 115, "bright": 123}
    assert am.CONTROL_REGISTERS["light_brightness"] == "D03105"


@pytest.mark.parametrize("key,raw,label", [("fan_speed", 17, "auto"), ("fan_mode", 3, "manual")])
def test_fan_status_does_not_write(key, raw, label):
    ent = _entity(key, {"D0310C": raw})
    assert label in ent.options
    asyncio.run(ent.async_select_option(label))
    ent.coordinator.set_mode.assert_not_awaited()
    ent.coordinator.set_register.assert_not_awaited()
