import json
from types import SimpleNamespace

import pytest
from custom_components.philips_airplus import diagnostics as d


@pytest.mark.parametrize('kind,model', [('Babel', 'CX7550/01'), ('Trident', 'CX3550/01')])
@pytest.mark.parametrize('endpoint', ['entry', 'device'])
@pytest.mark.asyncio
async def test_issue44_summary_does_not_export_unreviewed_data(kind, model, endpoint):
    entry = SimpleNamespace(entry_id='secret-entry', data={d.CONF_DEVICE_TYPE: kind,
        d.CONF_DEVICE_MODEL: model, 'metadata': 'secret-value'}, options={'secret-key': 42})
    coordinator = SimpleNamespace(_model_config={'read_only': True},
                                  device_state={'secret-register': 'secret-shadow'})
    hass = SimpleNamespace(data={d.DOMAIN: {entry.entry_id: coordinator}})
    if endpoint == 'entry':
        report = await d.async_get_config_entry_diagnostics(hass, entry)
    else:
        report = await d.async_get_device_diagnostics(hass, entry, object())
    assert 'secret' not in json.dumps(report)
    assert report == {'cloud_type': kind, 'model': model, 'model_supported': False,
                      'samples': [], 'shadow_available': True}


def test_samples():
    from custom_components.philips_airplus.fan_capture import capture
    history = []
    for n in range(70):
        history = capture(history, {'D03102': str(n), 'serial': 42, 'D03103': 'secret', 'D03104': 123456})
    assert history == [{'D03102': n} for n in range(10, 70)]
    assert capture(history, history[-1]) == history
