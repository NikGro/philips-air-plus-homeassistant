"""Cloud add and reauth must not overwrite an existing account's entry."""
from types import MappingProxyType
from unittest.mock import AsyncMock, Mock, patch

import pytest
from homeassistant.config_entries import ConfigEntries, ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import AbortFlow

from custom_components.philips_airplus import config_flow as cf
SIGNING_KEY = 'a_' + 'A' * 32


@pytest.mark.asyncio
@pytest.mark.parametrize('source,uid,device_id,outcome,shared_first', [
    ('user', 'second-account', 'second-device', 'create_entry', False),
    ('user', 'second-account', 'second-device', 'no_devices', False),
    ('user', 'second-account', 'second-device', 'unsupported_model', False),
    ('user', 'second-account', 'second-device', 'cannot_connect', False),
    ('user', 'first-account', 'second-device', 'create_entry', False),
    ('user', 'first-account', 'first-device', 'already_configured', False),
    ('user', 'second-account', 'second-device', 'create_entry', True),
    ('user', 'second-account', 'first-device', 'already_configured', False),
    ('reauth', 'second-account', 'second-device', 'wrong_account', False),
    ('reauth', 'first-account', 'second-device', 'device_not_found', False),
    ('reauth', 'first-account', 'first-device', 'reauth_successful', False),
])
async def test_cloud_account_isolation(tmp_path, source, uid, device_id, outcome, shared_first):
    hass = HomeAssistant(str(tmp_path))
    hass.config_entries = ConfigEntries(hass, {})
    original = {
        cf.CONF_AUTH_MODE: cf.AUTH_MODE_AIRPLUS_CLOUD,
        cf.CONF_USER_ID: 'first-account',
        cf.CONF_DEVICE_UUID: 'first-device',
        cf.CONF_SIGNING_KEY: 'old-key',
    }
    entry = ConfigEntry(
        domain=cf.DOMAIN, title='First purifier', version=1, minor_version=1,
        data=original, options={}, source='user',
        unique_id=f'{cf.AUTH_MODE_AIRPLUS_CLOUD}:first-device',
        discovery_keys=MappingProxyType({}), subentries_data=[],
    )
    hass.config_entries._entries[entry.entry_id] = entry
    hass.config_entries._async_schedule_save = Mock()
    hass.config_entries.async_reload = AsyncMock(return_value=True)
    flow = cf.PhilipsAirplusConfigFlow()
    flow.hass = hass
    flow.handler = cf.DOMAIN
    flow.context = {'source': source, 'entry_id': entry.entry_id} if source == 'reauth' else {'source': source}
    if source == 'reauth':
        assert (await flow.async_step_reauth())['step_id'] == 'email'
    else:
        assert (await flow.async_step_user())['step_id'] == 'auth_method'
        assert (await flow.async_step_auth_method({'auth_method': cf.AUTH_MODE_AIRPLUS_CLOUD}))['step_id'] == 'email'

    records = [{'device_id': device_id, 'device_info': {
        'name': 'Discovered purifier', 'type': 'Cobra', 'modelid': 'AC2221/13',
    }}]
    if outcome == 'no_devices':
        records.clear()
    elif outcome == 'unsupported_model':
        records[0]['device_info'].update(type='Babel', modelid='CX7550/01')
    discovery = AsyncMock(return_value=records)
    if outcome == 'cannot_connect':
        discovery.side_effect = cf.AirCloudError('simulated discovery failure')
    if shared_first:
        records.insert(0, {**records[0], 'device_id': 'first-device'})
    selection = str(int(shared_first))
    session = Mock()
    with (
        patch.object(cf, 'async_get_clientsession', return_value=session),
        patch.object(cf, 'load_signing_key', AsyncMock(return_value=SIGNING_KEY)),
        patch.object(cf.AirCloudOTP, 'send', AsyncMock(return_value='verification')),
        patch.object(cf.AirCloudOTP, 'verify', AsyncMock(return_value=uid)),
        patch.object(cf.AirCloudClient, 'devices', discovery) as devices,
        patch.object(cf, 'AirCloudClient', wraps=cf.AirCloudClient) as client,
    ):
        assert (await flow.async_step_email({'email': 'tester@example.com'}))['step_id'] == 'email_otp'
        result = await flow.async_step_email_otp({'otp_code': '123456'})

    if outcome in {'no_devices', 'unsupported_model'}:
        assert result['type'] == 'abort'
        assert result['reason'] == outcome
    elif outcome == 'cannot_connect':
        assert result['step_id'] == 'email_otp'
        assert result['errors'] == {'base': outcome}
    elif source == 'user':
        assert result['step_id'] == 'select_device'
        if outcome == 'already_configured':
            with pytest.raises(AbortFlow) as aborted:
                await flow.async_step_select_device({'device': selection})
            assert aborted.value.reason == outcome
        else:
            result = await flow.async_step_select_device({'device': selection})
            assert result['type'] == outcome
            assert result['data'][cf.CONF_USER_ID] == uid
            assert result['data'][cf.CONF_DEVICE_UUID] == device_id
            assert result['context']['unique_id'] != entry.unique_id
    else:
        assert result['type'] == 'abort'
        assert result['reason'] == outcome

    if outcome == 'reauth_successful':
        assert entry.data[cf.CONF_SIGNING_KEY] == SIGNING_KEY
        assert entry.data[cf.CONF_USER_ID] == original[cf.CONF_USER_ID]
        assert entry.data[cf.CONF_DEVICE_UUID] == original[cf.CONF_DEVICE_UUID]
        hass.config_entries.async_reload.assert_awaited_once_with(entry.entry_id)
    else:
        assert dict(entry.data) == original
        hass.config_entries.async_reload.assert_not_awaited()
    if outcome == 'wrong_account':
        client.assert_not_called()
        devices.assert_not_awaited()
    else:
        client.assert_called_once_with(session, uid, SIGNING_KEY)
        devices.assert_awaited_once()
