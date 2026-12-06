"""Public discovery permissions, authoritative room membership and resource lifecycle."""
from copy import deepcopy

from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from custom_components.comfort_sense.dashboard import (
    CARD_PATH, LEGACY_PATH, async_setup_dashboard, dashboard_snapshot,
)

async def setup(hass):
    hass.states.async_set('switch.heat', 'off')
    hass.states.async_set('sensor.room', '20', {'device_class':'temperature', 'unit_of_measurement':'°C'})
    hass.states.async_set('sensor.outside', '7', {'device_class':'temperature', 'unit_of_measurement':'°C'})
    entry = MockConfigEntry(domain='comfort_sense', version=4, data={
        'name':'Console thermostat', 'heater':'switch.heat', 'outdoor_sensor':'sensor.outside',
        'rooms':[{'id':'room','name':'Bedroom','temperature_sensors':['sensor.room'],'occupancy_sensors':[]}]})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_packaged_card_is_served_and_readable_without_admin(hass, hass_client, hass_ws_client, hass_read_only_user):
    entry = await setup(hass)
    client = await hass_client()
    response = await client.get(CARD_PATH)
    assert response.status == 200
    assert 'javascript' in response.content_type
    assert b'comfort-sense-card-editor' in await response.read()
    refresh = await hass.auth.async_create_refresh_token(hass_read_only_user, client_id='https://dashboard.invalid/')
    ws = await hass_ws_client(hass, hass.auth.async_create_access_token(refresh))
    await ws.send_json({'id': 1, 'type': 'comfort_sense/dashboard'})
    response = await ws.receive_json()
    assert response['success']
    thermostat = response['result']['thermostats'][0]
    assert thermostat['rooms'][0]['id'] == 'room'
    assert thermostat['rooms'][0]['name'] == 'Bedroom'
    assert thermostat['rooms'][0]['temperature'] == 'sensor.console_thermostat_bedroom_temperature'
    assert thermostat['rooms'][0]['occupancy'] == 'sensor.console_thermostat_bedroom_occupancy'
    assert thermostat['source'] == 'select.console_thermostat_temperature_source'
    assert thermostat['demand'] == 'sensor.console_thermostat_heat_demand'
    assert thermostat['relay'] == 'switch.heat'
    assert 'config' not in thermostat
    assert entry.entry_id not in thermostat


async def test_discovery_tracks_entity_and_room_changes_through_unavailability(hass, hass_admin_user):
    entry = await setup(hass)
    registry = er.async_get(hass)
    registry.async_update_entity('sensor.console_thermostat_bedroom_temperature', new_entity_id='sensor.renamed_temperature')
    registry.async_update_entity('select.console_thermostat_temperature_source', new_entity_id='select.renamed_source')
    await hass.async_block_till_done()
    row = dashboard_snapshot(hass, hass_admin_user)['thermostats'][0]
    assert row['source'] == 'select.renamed_source'
    assert row['rooms'][0]['temperature'] == 'sensor.renamed_temperature'
    hass.states.async_set(row['entity'], 'unavailable')
    assert dashboard_snapshot(hass, hass_admin_user)['thermostats'][0]['rooms'] == row['rooms']
    config = deepcopy(dict(entry.data))
    config['rooms'][0]['name'] = 'Office'
    config['rooms'].append({'id':'utility', 'name':'Utility', 'temperature_sensors':['sensor.room'], 'occupancy_sensors':[]})
    hass.config_entries.async_update_entry(entry, options=config)
    await hass.async_block_till_done()
    row = dashboard_snapshot(hass, hass_admin_user)['thermostats'][0]
    assert [r['name'] for r in row['rooms']] == ['Office', 'Utility']
    config['rooms'] = config['rooms'][1:]
    hass.config_entries.async_update_entry(entry, options=config)
    await hass.async_block_till_done()
    assert [r['id'] for r in dashboard_snapshot(hass, hass_admin_user)['thermostats'][0]['rooms']] == ['utility']


async def test_resource_migrates_only_owned_urls_and_updates_once(hass):
    await setup(hass)
    resources = hass.data[LOVELACE_DATA].resources
    for item in list(resources.async_items()):
        await resources.async_delete_item(item['id'])
    unrelated = await resources.async_create_item({'url':'/local/another-card.js?v=1', 'res_type':'module'})
    legacy = await resources.async_create_item({'url':LEGACY_PATH+'?v=old', 'res_type':'module'})
    await resources.async_create_item({'url':CARD_PATH+'?v=old', 'res_type':'module'})
    await async_setup_dashboard(hass, '0.8.5a1')
    items = resources.async_items()
    assert len(items) == 2
    assert unrelated in items
    installed = next(r for r in items if r['id'] == legacy['id'])
    assert installed['url'] == CARD_PATH+'?v=0.8.5a1'
    assert installed['type'] == 'module'
    await async_setup_dashboard(hass, '0.8.5a1')
    assert resources.async_items() == items
    await async_setup_dashboard(hass, '0.8.5a2')
    assert next(r for r in resources.async_items() if r['id'] == legacy['id'])['url'] == CARD_PATH+'?v=0.8.5a2'


async def test_yaml_resources_are_left_for_the_owner(hass):
    await setup(hass)
    lovelace = hass.data[LOVELACE_DATA]
    before = deepcopy(lovelace.resources.async_items())
    lovelace.resource_mode = 'yaml'
    await async_setup_dashboard(hass, '0.8.5a9')
    assert lovelace.resources.async_items() == before


async def test_catalog_excludes_entities_outside_read_permissions(hass, hass_admin_user):
    from unittest.mock import Mock
    await setup(hass)
    user = Mock()
    user.permissions.check_entity.side_effect = lambda entity_id, policy: entity_id.startswith('climate.')
    row = dashboard_snapshot(hass, user)['thermostats'][0]
    assert row['source'] is None and row['relay'] is None
    assert row['rooms'][0]['temperature'] is None
    user.permissions.check_entity.return_value = False
    user.permissions.check_entity.side_effect = None
    assert dashboard_snapshot(hass, user)['thermostats'] == []
