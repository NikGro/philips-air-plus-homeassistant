"""Debug mode: unmapped devices log only type and model, diagnostics show reviewed fields only."""
import json
import logging
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.core import HomeAssistant

from custom_components.philips_airplus import diagnostics
from custom_components.philips_airplus.airmatters import describe_unsupported
from custom_components.philips_airplus.airmatters_coordinator import AirCloudCoordinator
from custom_components.philips_airplus.config_flow import PhilipsAirplusConfigFlow
from custom_components.philips_airplus.const import *
from ha_tests.test_cloud import KEY, STATE, entry

WATER = {'device_id': 'secret_device_id_123', 'device_info': {'name': 'Kitchen Water', 'type': 'Water',
         'modelid': 'AC3421/13', 'is_online': True, 'mac': 'AA:BB:CC:DD:EE:FF'}}


async def _otp(tmp_path, devices):
    flow = PhilipsAirplusConfigFlow(); flow.hass = HomeAssistant(str(tmp_path))
    flow._auth_mode = AUTH_MODE_AIRPLUS_CLOUD
    flow._email = 'owner@example.com'; flow._cloud_key = KEY; flow._vtoken = 'verification'
    with patch('custom_components.philips_airplus.config_flow.async_get_clientsession', return_value=Mock()), \
         patch('custom_components.philips_airplus.config_flow.AirCloudOTP.verify', AsyncMock(return_value='test_uid')), \
         patch('custom_components.philips_airplus.config_flow.AirCloudClient.devices', AsyncMock(return_value=devices)):
        return await flow.async_step_email_otp({'otp_code': '123456'})


@pytest.mark.asyncio
async def test_unmapped_device_is_offered_and_logs_only_type_and_model(tmp_path, caplog):
    with caplog.at_level(logging.WARNING):
        result = await _otp(tmp_path, [WATER])
    assert result['type'] == 'form' and result['step_id'] == 'select_device'
    text = caplog.text
    assert 'AC3421/13 (type Water)' in text and 'read-only' in text
    for secret in ('secret_device_id_123', 'Kitchen Water', 'AA:BB:CC:DD:EE:FF', 'owner@example.com', 'test_uid'):
        assert secret not in text
    for secret in ('secret_device_id_123', 'AA:BB:CC:DD:EE:FF', 'owner@example.com', 'test_uid'):
        assert secret not in json.dumps(result, default=str)


@pytest.mark.asyncio
async def test_supported_and_rejected_device_in_one_account_still_offers_the_supported_one(tmp_path):
    good = {'device_id': 'g1', 'device_info': {'name': 'Study', 'type': 'Cobra', 'modelid': 'AC2221/13', 'is_online': True}}
    result = await _otp(tmp_path, [WATER, good])
    assert result['type'] == 'form' and result['step_id'] == 'select_device'


def test_describe_unsupported_never_passes_through_odd_values():
    assert describe_unsupported({'modelid': 'AC3420/10', 'type': 'Water'}) == 'AC3420/10 (type Water)'
    assert describe_unsupported({'modelid': 'x@y.de', 'type': None}) == 'unknown (type unknown)'
    assert describe_unsupported({'modelid': 'A' * 60, 'type': {'a': 1}}) == 'unknown (type unknown)'
    assert describe_unsupported({}) == 'unknown (type unknown)'


@pytest.mark.asyncio
async def test_diagnostics_report_drops_identifiers_and_keeps_reviewed_values(tmp_path):
    hass = HomeAssistant(str(tmp_path)); config = entry()
    with patch('custom_components.philips_airplus.airmatters_coordinator.async_get_clientsession', return_value=Mock()):
        coordinator = AirCloudCoordinator(hass, config)
    coordinator._device_state = {**STATE, 'serial': 'SN123456', 'wifi_ssid': 'HomeNet', 'D01S05': 'AA:BB:CC:DD:EE:FF',
                                 'contact': 'owner@example.com', 'D01S06': '192.168.1.20', 'D99999': 7}
    hass.data.setdefault(DOMAIN, {})[config.entry_id] = coordinator
    report = await diagnostics.async_get_config_entry_diagnostics(hass, config)
    flat = json.dumps(report, default=str)
    for secret in ('test_uid', KEY, 'test_purifier', 'Bedroom', 'SN123456', 'HomeNet', 'AA:BB:CC:DD:EE:FF',
                   'owner@example.com', '192.168.1.20'):
        assert secret not in flat, secret
    assert report['model'] == 'AC3220/10' and report['cloud_type'] == 'Unicorn' and report['model_supported'] is True
    assert report['setup_option'] == AUTH_MODE_AIRPLUS_CLOUD
    assert report['shadow']['D03102'] == 1 and report['shadow']['D0520D'] == 451
    assert 'D99999' not in flat and report['shadow_fields_omitted'] == 6
    assert 'entry' not in report
    assert 'D03102' not in report['shadow_fields_not_in_model_mapping']
    assert report['integration_version'] and report['home_assistant_version']


@pytest.mark.asyncio
async def test_diagnostics_for_entry_without_coordinator(tmp_path):
    hass = HomeAssistant(str(tmp_path)); config = entry()
    report = await diagnostics.async_get_config_entry_diagnostics(hass, config)
    assert report['coordinator'] is None and report['shadow'] == {} and report['model'] == 'AC3220/10'
