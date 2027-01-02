"""AC4236 (classic shadow keys) profile, write allow list and read-only mode for unmapped models."""
import asyncio
import logging
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.philips_airplus import airmatters_mqtt as m
from custom_components.philips_airplus.airmatters import AirCloudError
from custom_components.philips_airplus.airmatters_coordinator import AirCloudCoordinator
from custom_components.philips_airplus.airmatters_model import (
    classic_filter_info, cloud_config, filter_info_for, model_config)
from custom_components.philips_airplus.fan import PhilipsAirplusFan
from custom_components.philips_airplus.select import PhilipsAirplusProfileSelect
from custom_components.philips_airplus.sensor import ALL_SENSOR_DESCRIPTIONS, PhilipsAirplusSensor
from custom_components.philips_airplus.switch import ALL_SWITCH_DESCRIPTIONS, PhilipsAirplusSwitch

# Reported shadow of an AC4236/14 (firmware Ms4418), identifiers removed.
STATE = {"pwr": "1", "mode": "M", "om": "2", "uil": "1", "aqil": 100, "cl": False, "ddp": "2",
         "pm25": 1, "iaql": 1, "tvoc": 1, "rssi": -55, "err": 49153,
         "fltsts0": 0, "fltsts1": 432, "fltsts2": 65535, "fltt1": "A3", "fltt2": "none",
         "flttotal0": 720, "flttotal1": 4800, "flttotal2": 65535}


def _coordinator(state, model="AC4236/14", kind="AC4236"):
    c = object.__new__(AirCloudCoordinator)
    c._model_config = cloud_config(model, kind)
    c._device_state = dict(state)
    c.data = {"device_state": dict(state), "filter_info": filter_info_for(c._model_config, state)}
    return c


def test_profile_selection():
    assert model_config("AC4236/14", "AC4236")["protocol"] == "classic"
    assert model_config("AC4236/14", "Unicorn") == {}
    assert "protocol" not in model_config("AC3220/10", "Unicorn")
    read_only = cloud_config("AC9999/10", "Mystery")
    assert read_only["read_only"] and read_only["modes"] == {} and read_only["switches"] == []


def test_filters_skip_empty_slot():
    info = classic_filter_info(STATE)
    assert info["prefilter_percentage"] == 0 and info["hepa_percentage"] == 9
    assert info["hepa_hours_remaining"] == 432 and info["hepa_type"] == "A3"
    assert not any(k.startswith("carbon") for k in info)


@pytest.mark.parametrize("state, preset, percentage", [
    ({}, "Speed2", 75),
    ({"mode": "AG", "om": "1"}, "Auto", None),
    ({"mode": "T", "om": "t"}, "Turbo", 100),
    ({"mode": "AS", "om": "as"}, "Allergy Sleep", None),
    ({"pwr": "0", "om": "0"}, None, 0),
    ({"pwr": "0", "mode": "AG", "om": "0"}, None, 0),
])
def test_fan_state(state, preset, percentage):
    fan = object.__new__(PhilipsAirplusFan)
    fan.coordinator = _coordinator({**STATE, **state})
    assert fan.is_on is (state.get("pwr", "1") == "1")
    assert fan.preset_mode == preset and fan.percentage == percentage and fan.speed_count == 4


def test_sensors_and_switches():
    c = _coordinator(STATE)
    values = {}
    for key in c._model_config["sensors"]:
        sensor = object.__new__(PhilipsAirplusSensor)
        sensor.coordinator, sensor.entity_description = c, ALL_SENSOR_DESCRIPTIONS[key]
        values[key] = sensor.native_value
    assert values["pm25"] == 1 and values["allergen_index"] == 1 and values["rssi"] == -55
    assert values["error_code"] == "0xC001" and values["filter_carbon_percentage"] is None
    switch = object.__new__(PhilipsAirplusSwitch)
    switch.coordinator, switch.entity_description = c, ALL_SWITCH_DESCRIPTIONS["child_lock"]
    assert switch.is_on is False
    switch.entity_description = ALL_SWITCH_DESCRIPTIONS["display_light"]
    assert switch.is_on is True


def test_commands_use_classic_keys():
    c = _coordinator(STATE)
    sent = []
    c._command = AsyncMock(side_effect=lambda desired: sent.append(desired))
    asyncio.run(c.set_power(False))
    asyncio.run(c.set_mode("Turbo"))
    asyncio.run(c.set_property("child_lock", 1))
    asyncio.run(c.set_property("display_light", 0))
    asyncio.run(c.set_property("display_brightness", "25"))
    asyncio.run(c.set_property("preferred_index", "pm25"))
    assert sent == [{"pwr": "0"}, {"pwr": "1", "mode": "T", "om": "t"}, {"cl": True}, {"uil": "0"},
                    {"aqil": 25}, {"ddp": "1"}]
    for key, value in (("display_brightness", "40"), ("preferred_index", "x"), ("beep", 1)):
        with pytest.raises(HomeAssistantError):
            asyncio.run(c.set_property(key, value))


def test_every_profile_value_passes_the_allow_list():
    c = _coordinator(STATE)
    c._closing, c._online, c._has_state = False, True, True
    c._mqtt = Mock(connected=True, update=AsyncMock())
    c.async_request_refresh = AsyncMock()
    config = c._model_config
    for preset in config["modes"]:
        asyncio.run(c.set_mode(preset))
    for key in config["switch_values"]:
        asyncio.run(c.set_property(key, True))
        asyncio.run(c.set_property(key, False))
    for key, spec in config["selects"].items():
        for option in spec["options"].values():
            asyncio.run(c.set_property(key, option))
    t = object.__new__(m.AirCloudMQTT)
    t._request = AsyncMock(return_value={})
    for call in c._mqtt.update.await_args_list:
        desired, writable = call.args
        assert writable is config["writable"]
        asyncio.run(t.update(desired, writable))


def test_unmapped_model_sends_nothing():
    c = _coordinator(STATE, "AC9999/10", "Mystery")
    with pytest.raises(HomeAssistantError):
        asyncio.run(c._command({"pwr": "1"}))


def test_writable_allow_list_checks_type_and_value():
    t = object.__new__(m.AirCloudMQTT)
    t._request = AsyncMock(return_value={})
    writable = model_config("AC4236/14", "AC4236")["writable"]
    for bad in ({"om": 2}, {"aqil": 40}, {"aqil": "25"}, {"cl": 1}, {"pwr": True}, {"mode": "X"}, {"D03102": 1}, {}):
        with pytest.raises(AirCloudError):
            asyncio.run(t.update(bad, writable))
    asyncio.run(t.update({"om": "t", "mode": "T", "pwr": "1"}, writable))
    t._request.assert_awaited_once()


def test_raw_shadow_log_drops_identifiers(caplog):
    t = object.__new__(m.AirCloudMQTT)
    t._closed, t._metadata_only, t._prefix, t._pending, t._reported, t._version = False, True, "p", {}, {}, -1
    t._on_state = lambda state: None
    reported = {"DeviceId": "secret_id", "name": "Kitchen", "pwr": "1", "D01234": 87354621, "opaque_key": "opaque_value", "D01S03": "Bedroom",
                "D01S0D": "123456789012", "wifi_ssid": "HomeNet", "MacAddress": "mac_secret", "serialNumber": "SN1",
                "productId": "prod_secret", "enduserId": "user_secret", "ipaddr": "ip_secret", "id": "AA:BB:CC:DD:EE:FF"}
    payload = {"state": {"reported": reported},
               "metadata": {"reported": {"DeviceId": {"timestamp": 1}}}, "version": 1, "clientToken": "tok"}
    with caplog.at_level(logging.DEBUG, logger=m.__name__):
        t._handle_message("p/get/accepted", payload)
    assert "Air+ read-only shadow received" in caplog.text
    assert all(value not in caplog.text for value in ("D01234", "87354621", "opaque_key", "opaque_value"))
    for secret in ("secret_id", "Kitchen", "Bedroom", "123456789012", "HomeNet", "mac_secret", "SN1", "prod_secret", "user_secret",
                   "ip_secret", "AA:BB:CC:DD:EE:FF", "tok"):
        assert secret not in caplog.text


def test_brightness_select_shows_app_value_without_writing_it():
    c = _coordinator({**STATE, "aqil": 10})
    spec = c._model_config["selects"]["display_brightness"]
    sel = object.__new__(PhilipsAirplusProfileSelect)
    sel.coordinator, sel._key, sel._raw_key = c, "display_brightness", spec["key"]
    sel._map = {str(raw): option for raw, option in spec["options"].items()}
    sel._attr_options = list(sel._map.values())
    assert sel.current_option == "10" and sel.options[0] == "10"
    for raw in ("100", 100):  # reported as str or int: same option, no extra entry
        c.data["device_state"]["aqil"] = raw
        assert sel.current_option == "100" and sel.options == sel._attr_options
    c.data["device_state"]["aqil"] = 10
    c.set_property = AsyncMock()
    asyncio.run(sel.async_select_option("10"))
    c.set_property.assert_not_awaited()
    asyncio.run(sel.async_select_option("50"))
    c.set_property.assert_awaited_once_with("display_brightness", "50")


def test_diagnostics_know_classic_keys_and_flag_unmapped_models():
    from types import SimpleNamespace
    from custom_components.philips_airplus import diagnostics
    from custom_components.philips_airplus.const import DOMAIN
    entry = SimpleNamespace(entry_id="e", data={}, options={})
    for model, kind, supported, unmapped in (("AC4236/14", "AC4236", True, ["rddp"]),
                                              ("AC9999/10", "Mystery", False, sorted([*STATE, "rddp"]))):
        c = _coordinator({**STATE, "rddp": "2"}, model, kind)
        report = diagnostics.build_report(SimpleNamespace(data={DOMAIN: {"e": c}}), entry)
        assert report["model_supported"] is supported
        assert report["shadow_fields_not_in_model_mapping"] == unmapped


def test_failed_shadow_get_is_tolerated_only_for_unmapped_models():
    for model, kind, tolerated in (("AC9999/10", "Mystery", True), ("AC4236/14", "AC4236", False)):
        c = _coordinator({}, model, kind)
        c._mqtt = Mock(connected=True, read=AsyncMock(side_effect=AirCloudError("rejected")))
        if tolerated:
            asyncio.run(c._read_shadow())
        else:
            with pytest.raises(AirCloudError):
                asyncio.run(c._read_shadow())


def test_filter_sensors_are_added_when_the_slot_reports_values():
    from types import SimpleNamespace
    from custom_components.philips_airplus import sensor
    from custom_components.philips_airplus.const import DOMAIN
    without_filters = {k: v for k, v in STATE.items() if not k.startswith("flt")}
    c = _coordinator(without_filters)
    listeners, added = [], []
    c.async_add_listener = lambda cb: listeners.append(cb) or (lambda: listeners.remove(cb))
    entry = Mock(entry_id="e", data={"device_uuid": "u", "device_name": "n"})
    asyncio.run(sensor.async_setup_entry(SimpleNamespace(data={DOMAIN: {"e": c}}), entry,
                                         lambda entities: added.extend(e.entity_description.key for e in entities)))
    assert "pm25" in added and not any(k.startswith("filter_") for k in added)
    for state, expected in ((STATE, {"prefilter", "hepa"}),
                            ({**STATE, "fltsts2": 100, "flttotal2": 200, "fltt2": "C7"}, {"prefilter", "hepa", "carbon"})):
        c.data = {"device_state": state, "filter_info": filter_info_for(c._model_config, state)}
        listeners[0]()
        assert {k.split("_")[1] for k in added if k.startswith("filter_")} == expected
    assert len(added) == len(set(added)) and listeners == []


def test_turn_on_with_percentage_and_preset_keeps_the_preset():
    fan = object.__new__(PhilipsAirplusFan)
    fan.coordinator = _coordinator(STATE)
    sent = []
    fan.coordinator._command = AsyncMock(side_effect=lambda desired: sent.append(desired))
    asyncio.run(fan.async_turn_on(percentage=50, preset_mode="Auto"))
    assert sent[-1] == {"pwr": "1", "mode": "AG"}
    asyncio.run(fan.async_turn_on(percentage=50))
    assert sent[-1] == {"pwr": "1", "mode": "M", "om": "1"}


@pytest.mark.parametrize("info", [{"modelid": "AC4236/14"}, {"type": "AC4236"}])
def test_mapped_entry_keeps_profile_when_device_list_lacks_model_or_type(info):
    c = _coordinator(STATE)
    record = {"device_id": "d", "device_info": {**info, "is_online": True}}
    c.device_id, c._client = "d", Mock(devices=AsyncMock(return_value=[record]))
    with pytest.raises(AirCloudError):
        asyncio.run(c._read_device_info())
    assert c._model_config["protocol"] == "classic"


def test_raw_state_sensor_redacts_and_skips_recorder():
    from custom_components.philips_airplus.sensor import PhilipsAirplusRawStateSensor
    c = _coordinator({"pwr": "1", "DeviceId": "secret_id", "D01S03": "Bedroom"}, "AC9999/10", "Mystery")
    c._closing, c._online, c._has_state, c._mqtt = False, True, True, Mock(connected=True)
    sensor = object.__new__(PhilipsAirplusRawStateSensor)
    sensor.coordinator = c
    attrs = sensor.extra_state_attributes
    assert sensor.native_value == 3 and set(attrs) == {"connected", "last_update"}
    assert "secret_id" not in str(attrs) and "Bedroom" not in str(attrs)
    assert {"last_update"} <= PhilipsAirplusRawStateSensor._unrecorded_attributes
    assert c._model_config["name"] == "Philips AC9999/10 (type Mystery)"


def test_raw_state_sensor_is_removed_once_the_model_is_mapped(monkeypatch):
    from types import SimpleNamespace
    import custom_components.philips_airplus as integration
    registry = Mock(async_get_entity_id=Mock(return_value="sensor.purifier_raw_data"))
    monkeypatch.setattr(integration.er, "async_get", lambda hass: registry)
    entry = SimpleNamespace(data={"device_uuid": "u"})
    integration._remove_raw_state_sensor(None, entry, _coordinator(STATE, "AC9999/10", "Mystery"))
    registry.async_remove.assert_not_called()
    integration._remove_raw_state_sensor(None, entry, _coordinator(STATE))
    registry.async_get_entity_id.assert_called_once_with("sensor", "philips_airplus", "u_raw_state")
    registry.async_remove.assert_called_once_with("sensor.purifier_raw_data")
