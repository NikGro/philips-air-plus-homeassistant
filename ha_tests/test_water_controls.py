"""Experimental controls for AC3420/AC3421 (issue #24): write whitelist, value checks, model gating."""
import asyncio
import json
import pathlib
from unittest import mock

import pytest

from custom_components.philips_airplus import airmatters_model as am, number, select
from custom_components.philips_airplus.airmatters import AirCloudError


def _transport():
    from custom_components.philips_airplus import airmatters_mqtt as m
    obj = object.__new__(m.AirCloudMQTT)
    obj._request = mock.AsyncMock(return_value={})
    return obj


@pytest.mark.parametrize("desired", [{"D03128": 40}, {"D03128": 50}, {"D03128": 60}, {"D03128": 70}, {"D03130": 0}, {"D03130": 100}, {"D03135": 2}, {"D03102": 1}, {"D03104": 101, "D03105": 101}, {"D03104": 0, "D03105": 0}, {"D03104": 123, "D03105": 123}])
def test_allowed_writes(desired):
    t = _transport()
    asyncio.run(t.update(desired))
    t._request.assert_awaited_once_with("update", desired)


@pytest.mark.parametrize("desired", [{"D03128": 10}, {"D03128": 30}, {"D03128": 80}, {"D03128": 90}, {"D03128": 35}, {"D03128": 45}, {"D03128": 55}, {"D03128": 85}, {"D03128": 50.0}, {"D03128": True},
                                     {"D03130": 50}, {"D03135": 3}, {"D03135": "1"}, {"D03240": 0}, {"D0311F": 1}, {}, {"D03104": 101}, {"D03105": 115}, {"D03104": 101, "D03105": 115}, {"D03104": 50, "D03105": 50}])
def test_rejected_writes(desired):
    t = _transport()
    with pytest.raises(AirCloudError):
        asyncio.run(t.update(desired))
    t._request.assert_not_awaited()


def test_controls_only_on_water_models():
    for m in ("AC3420/10", "AC3421/13"):
        assert am.model_config(m, "Unicorn")["controls"] == ["target_humidity", "light_mode", "beep", "light_brightness"]
    for m in ("AC3210/12", "AC3220/10", "AC3221/13", "AC2221/13"):
        t = "Cobra" if m.startswith("AC2221") else "Unicorn"
        assert "controls" not in am.model_config(m, t)


def test_option_values_match_sensor_mappings():
    assert select.OPTIONS["light_mode"] == {v: k for k, v in {0: "off", 1: "air_quality", 2: "mood_light"}.items()} or \
        {k: v for k, v in select.OPTIONS["light_mode"].items()} == {"off": 0, "air_quality": 1, "mood_light": 2}
    for k, v in select.OPTIONS["light_mode"].items():
        assert am.light_mode_state(v) == k
    for k, v in select.OPTIONS["beep"].items():
        assert am.beep_state(v) == k


def test_enabled_by_default_step_10_and_translated():
    assert number.DESCRIPTIONS["target_humidity"].entity_registry_enabled_default
    assert all(d.entity_registry_enabled_default for d in select.DESCRIPTIONS.values())
    nd = number.DESCRIPTIONS["target_humidity"]
    assert (nd.native_min_value, nd.native_max_value, nd.native_step) == (40, 70, 10)
    base = pathlib.Path(number.__file__).parent
    for n in ("strings.json", "translations/en.json", "translations/de.json", "translations/fr.json"):
        e = json.loads((base / n).read_text())["entity"]
        assert "target_humidity_control" in e["number"]
        assert set(e["select"]["beep_control"]["state"]) == {"on", "off"}
        assert set(e["select"]["light_mode_control"]["state"]) == {"off", "air_quality", "mood_light"}


def test_brightness_values_and_register():
    assert select.OPTIONS["light_brightness"] == {"off": 0, "auto": 101, "low": 115, "bright": 123}
    assert am.CONTROL_REGISTERS["light_brightness"] == "D03105"
