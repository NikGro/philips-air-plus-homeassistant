"""Debug log of register changes (issue #24): shows what the app changes, no identifiers."""
import logging

from custom_components.philips_airplus import airmatters_mqtt as m


def _t(reported):
    obj = object.__new__(m.AirCloudMQTT)
    obj._reported = dict(reported)
    return obj


def test_changes_and_desired_are_logged(caplog):
    t = _t({"D03128": 50, "D03130": 100})
    state = {"reported": {"D03128": 55, "D03130": 100, "DeviceId": "secret", "wifilog": "x"}, "desired": {"D03128": 55}}
    with caplog.at_level(logging.DEBUG, logger=m.__name__):
        t._log_changes("things/x/shadow/update/documents", state)
    text = caplog.text
    assert "'D03128': 55" in text and "desired={'D03128': 55}" in text
    assert "secret" not in text and "wifilog" not in text and "D03130" not in text.split("desired")[0]


def test_nothing_logged_without_changes_and_robust(caplog):
    t = _t({"D03128": 50})
    with caplog.at_level(logging.DEBUG, logger=m.__name__):
        t._log_changes("x/documents", {"reported": {"D03128": 50}})
        t._log_changes("x/documents", None)
        t._log_changes("x/documents", {"reported": "bad"})
    assert "reported changes" not in caplog.text
