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
        assert am.model_config(m, "Unicorn")["controls"] == ["target_humidity", "light_mode", "mood_colour", "beep", "light_brightness"]
    for m in ("AC3210/12", "AC3220/10", "AC3221/13", "AC2221/13", "AC0950/10"):
        t = "Cobra" if m.startswith("AC2221") else "Unicorn"
        assert "controls" not in am.model_config(m, t)


def test_option_values_match_sensor_mappings():
    assert select.OPTIONS["light_mode"] == {v: k for k, v in {0: "off", 1: "air_quality", 2: "mood_light"}.items()} or \
        {k: v for k, v in select.OPTIONS["light_mode"].items()} == {"off": 0, "air_quality": 1, "mood_light": 2}
    for k, v in select.OPTIONS["light_mode"].items():
        assert am.light_mode_state(v) == k
    for k, v in select.OPTIONS["beep"].items():
        assert am.beep_state(v) == k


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
        assert set(e["select"]["mood_colour_control"]["state"]) == {"warm", "dawn", "cool", "airy"}
        assert set(e["select"]["beep_control"]["state"]) == {"on", "off"}
        assert set(e["select"]["light_mode_control"]["state"]) == {"off", "air_quality", "mood_light"}


def test_mood_colour_values_from_the_app_log():
    # Issue #24, beta 7 log: the app writes {D03135: 2, D03137: n}; screenshots: 2 = dawn (Morgenrot), 4 = airy (Luftig).
    assert select.OPTIONS["mood_colour"] == {"warm": 1, "dawn": 2, "cool": 3, "airy": 4}
    assert am.CONTROL_REGISTERS["mood_colour"] == "D03137"


def _entity(key, state):
    from types import SimpleNamespace
    ent = object.__new__(select.PhilipsAirplusSelect)
    ent._key = key
    ent.coordinator = SimpleNamespace(data={"device_state": state}, set_mood_colour=mock.AsyncMock(),
                                      set_register=mock.AsyncMock(), set_light_brightness=mock.AsyncMock())
    return ent


def test_mood_colour_select_writes_mode_and_colour_together():
    ent = _entity("mood_colour", {"D03135": 1, "D03137": 1})
    asyncio.run(ent.async_select_option("airy"))
    ent.coordinator.set_mood_colour.assert_awaited_once_with(4)
    ent.coordinator.set_register.assert_not_awaited()


def test_mood_colour_state_only_while_mood_light_is_on():
    assert _entity("mood_colour", {"D03135": 2, "D03137": 2}).current_option == "dawn"
    assert _entity("mood_colour", {"D03135": 1, "D03137": 2}).current_option is None
    assert _entity("mood_colour", {"D03135": 2, "D03137": 9}).current_option is None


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
