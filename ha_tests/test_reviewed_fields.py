"""Sentinel tests: opaque values and identifiers used as keys must not reach any output."""
import json
import logging
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from custom_components.philips_airplus import airmatters_mqtt as m
from custom_components.philips_airplus import diagnostics
from custom_components.philips_airplus.airmatters_coordinator import AirCloudCoordinator
from custom_components.philips_airplus.airmatters_model import cloud_config, filter_info_for
from custom_components.philips_airplus.const import (
    AUTH_MODE_AIRPLUS_CLOUD, CONF_AUTH_MODE, CONF_DEVICE_MODEL, CONF_DEVICE_TYPE, DOMAIN)
from custom_components.philips_airplus.fan import PhilipsAirplusFan
from custom_components.philips_airplus.redact import (
    OMITTED, REVIEWED_FIELDS, omitted_count, reviewed_fields, reviewed_value)
from custom_components.philips_airplus.select import PhilipsAirplusProfileSelect
from custom_components.philips_airplus.sensor import (
    ALL_SENSOR_DESCRIPTIONS, PhilipsAirplusRawStateSensor, PhilipsAirplusSensor)

# Opaque on purpose: no MAC, e-mail, UUID or known key name that a pattern could catch.
VALUE = "SENTINELvalue7Qx"
KEY = "SENTINELkey9Zk"
NUMBER = 987654321012

METADATA = {"reported": {"pwr": {"timestamp": 1, "note": VALUE}, KEY: {"timestamp": 1}},
            KEY: {KEY: VALUE}, "opaque": VALUE}
# Every position an identifier can take: value, key, nested value, nested key, list, number.
STATE = {"pwr": "1", "D03102": 1, "metadata": METADATA, KEY: 1, "note": VALUE,
         "nested": {KEY: {KEY: VALUE}}, "items": [VALUE, {KEY: 1}], "pm25": NUMBER,
         "mode": VALUE, "om": {KEY: VALUE}, "D03221": [VALUE], "fltt1": VALUE}
SHOWN = {"pwr": "1", "D03102": 1, "pm25": OMITTED, "mode": OMITTED, "om": OMITTED,
         "D03221": OMITTED, "fltt1": OMITTED}
OMITTED_FIELDS = len(STATE) - len(SHOWN)


def _assert_clean(output):
    text = output if isinstance(output, str) else json.dumps(output, default=str)
    for sentinel in (VALUE, KEY, str(NUMBER), "metadata", "nested"):
        assert sentinel not in text, sentinel


def _coordinator(state, model="AC9999/10", kind="Mystery"):
    c = object.__new__(AirCloudCoordinator)
    c._model_config = cloud_config(model, kind)
    c._device_state = dict(state)
    c._closing, c._online, c._has_state, c._mqtt = False, True, True, Mock(connected=True)
    c.data = {"device_state": dict(state), "filter_info": filter_info_for(c._model_config, state)}
    return c


def _entity(cls, coordinator, **attributes):
    entity = object.__new__(cls)
    entity.coordinator = coordinator
    for name, value in attributes.items():
        setattr(entity, name, value)
    return entity


def test_only_reviewed_fields_with_reviewed_values_pass():
    assert reviewed_fields(STATE) == SHOWN
    assert omitted_count(STATE) == OMITTED_FIELDS
    for odd in (None, [], VALUE, 1):
        assert reviewed_fields(odd) == {} and omitted_count(odd) == 0


@pytest.mark.parametrize("key", sorted(REVIEWED_FIELDS))
def test_no_reviewed_field_passes_an_opaque_value(key):
    for value in (VALUE, NUMBER, -NUMBER, 1.5, {KEY: VALUE}, [VALUE], None):
        assert reviewed_value(key, value) == OMITTED


@pytest.mark.parametrize("model, kind", [("AC9999/10", "Mystery"), ("AC4236/14", "AC4236"), ("AC3220/10", "Unicorn")])
def test_diagnostics_hold_no_sentinel_and_no_entry_data(model, kind):
    entry = SimpleNamespace(entry_id="e", options={"option": VALUE, KEY: 1}, title=VALUE, data={
        CONF_AUTH_MODE: AUTH_MODE_AIRPLUS_CLOUD, CONF_DEVICE_MODEL: model, CONF_DEVICE_TYPE: kind,
        "custom": VALUE, KEY: {KEY: VALUE}})
    hass = SimpleNamespace(data={DOMAIN: {"e": _coordinator(STATE, model, kind)}})
    report = diagnostics.build_report(hass, entry)
    _assert_clean(report)
    assert "entry" not in report
    assert report["shadow"] == SHOWN and report["shadow_fields_omitted"] == OMITTED_FIELDS
    assert (report["model"], report["cloud_type"], report["setup_option"]) == (model, kind, AUTH_MODE_AIRPLUS_CLOUD)


def test_diagnostics_do_not_pass_odd_model_type_or_setup_option():
    entry = SimpleNamespace(entry_id="e", options={}, data={
        CONF_AUTH_MODE: VALUE, CONF_DEVICE_MODEL: VALUE, CONF_DEVICE_TYPE: KEY})
    report = diagnostics.build_report(SimpleNamespace(data={}), entry)
    _assert_clean(report)
    assert (report["model"], report["cloud_type"], report["setup_option"]) == ("unknown", "unknown", None)


def test_raw_data_sensor_attributes_hold_no_sentinel():
    attributes = _entity(PhilipsAirplusRawStateSensor, _coordinator(STATE)).extra_state_attributes
    _assert_clean(attributes)
    assert attributes["reported"] == SHOWN and attributes["omitted_fields"] == OMITTED_FIELDS


def test_attributes_of_mapped_entities_hold_no_sentinel():
    state = {"pwr": "1", "mode": VALUE, "err": VALUE, "aqil": VALUE,
             "fltsts1": 1, "flttotal1": 2, "fltt1": VALUE}
    c = _coordinator(state, "AC4236/14", "AC4236")
    sensors = {key: _entity(PhilipsAirplusSensor, c, entity_description=ALL_SENSOR_DESCRIPTIONS[key]).extra_state_attributes
               for key in ("error_code", "filter_hepa_percentage")}
    assert sensors["error_code"] == {"raw_value": OMITTED}
    assert sensors["filter_hepa_percentage"]["filter_type"] == OMITTED
    fan = _entity(PhilipsAirplusFan, c).extra_state_attributes
    assert fan["raw_mode"] == OMITTED
    select = _entity(PhilipsAirplusProfileSelect, c, _key="display_brightness", _raw_key="aqil",
                     _map={"50": "50"}, _attr_options=["50"])
    assert select.options == ["50"] and select.current_option is None
    _assert_clean([sensors, fan, select.extra_state_attributes])
    water = _coordinator({"D03240": VALUE}, "AC3420/10", "Unicorn")
    _assert_clean(_entity(PhilipsAirplusSensor, water,
                          entity_description=ALL_SENSOR_DESCRIPTIONS["water_tank"]).extra_state_attributes)


@pytest.mark.parametrize("topic, payload", [
    ("/get/accepted", {"state": {"reported": STATE, "desired": STATE, "delta": STATE}}),
    ("/update/accepted", {"state": {"desired": STATE, KEY: VALUE}}),
    ("/update/documents", {"current": {"state": {"reported": STATE}, "metadata": METADATA},
                           "previous": {"state": {"reported": STATE}, "metadata": METADATA}}),
    ("/get/rejected", {"code": 404, "message": VALUE}),
    ("/update/rejected", {"code": VALUE, "message": VALUE, KEY: VALUE}),
])
@pytest.mark.parametrize("log_payloads", [True, False])
def test_payload_log_holds_no_sentinel(caplog, topic, payload, log_payloads):
    t = object.__new__(m.AirCloudMQTT)
    t._closed, t._log_payloads, t._prefix, t._pending = False, log_payloads, f"$aws/things/{KEY}/shadow", {}
    t._reported, t._version, t._on_state = {}, -1, lambda state: None
    message = {**payload, "metadata": METADATA, "clientToken": VALUE, "version": NUMBER, KEY: VALUE}
    with caplog.at_level(logging.DEBUG, logger=m.__name__):
        t._handle_message(t._prefix + topic, message)
    _assert_clean(caplog.text)
    if log_payloads:
        assert f"Air+ shadow message on {topic}" in caplog.text
        if topic == "/get/accepted":
            assert '"pwr": "1"' in caplog.text and f'"reported_omitted": {OMITTED_FIELDS}' in caplog.text
        if topic == "/get/rejected":
            assert '"code": 404' in caplog.text
