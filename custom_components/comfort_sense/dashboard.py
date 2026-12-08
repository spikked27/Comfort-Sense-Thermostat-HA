"""Packaged dashboard resource and read-only discovery for ordinary HA users."""
import logging
from urllib.parse import urlsplit

import voluptuous as vol
from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.components.lovelace import LOVELACE_DATA, MODE_STORAGE
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN
from .settings import validate

_LOGGER = logging.getLogger(__name__)
CARD_PATH = "/comfort_sense_static/comfort-sense-card.js"
LEGACY_PATH = "/local/comfort-sense-dashboard.js"


def dashboard_snapshot(hass, user):
    """Resolve stable unique IDs, never guessed entity names or household lists."""
    registry = er.async_get(hass)
    devices = dr.async_get(hass)
    thermostats = []

    def visible(entity_id):
        if not entity_id or not user.permissions.check_entity(entity_id, POLICY_READ):
            return None
        return entity_id

    for entry in hass.config_entries.async_entries(DOMAIN):
        entities = er.async_entries_for_config_entry(registry, entry.entry_id)
        prefix = entry.entry_id + "_"
        mapped = {e.unique_id[len(prefix):]: visible(e.entity_id)
                  for e in entities if e.unique_id.startswith(prefix) and e.disabled_by is None}
        climate = mapped.get("climate")
        if not climate:
            continue
        config = validate({**entry.data, **entry.options})
        registered = registry.async_get(climate)
        device = devices.async_get(registered.device_id) if registered and registered.device_id else None
        name = (device.name_by_user if device else None) or config["name"]
        thermostats.append({
            "entity": climate, "name": name, "source": mapped.get("source"),
            "relay": visible(config["heater"]), "outdoor": visible(config["outdoor_sensor"]),
            "active_room": mapped.get("active_room"), "demand": mapped.get("duty"),
            "status": mapped.get("status"), "tuning": mapped.get("pid_tuning_status"),
            "ready_by": mapped.get("ready_by"), "heating_start": mapped.get("heating_start"),
            "minimum_occupancy": mapped.get("config_minimum_occupancy_minutes"),
            "rooms": [{"id": room["id"], "name": room["name"], "dynamic": True,
                       "temperature": mapped.get(room["id"] + "_temperature"),
                       "occupancy": mapped.get(room["id"] + "_occupancy")}
                      for room in config["rooms"]],
        })
    return {"thermostats": thermostats}


@websocket_api.websocket_command({vol.Required("type"): "comfort_sense/dashboard"})
@callback
def ws_dashboard(hass, connection, msg):
    connection.send_result(msg["id"], dashboard_snapshot(hass, connection.user))


async def async_setup_dashboard(hass, version):
    """Register one versioned module, migrating only this integration's old URL."""
    websocket_api.async_register_command(hass, ws_dashboard)
    lovelace = hass.data.get(LOVELACE_DATA)
    if not lovelace or lovelace.resource_mode != MODE_STORAGE:
        _LOGGER.info("For YAML dashboard resources, add %s with type: module", CARD_PATH)
        return
    resources = lovelace.resources
    if not resources.loaded:
        await resources.async_load()
        resources.loaded = True
    owned = [item for item in resources.async_items()
             if urlsplit(item["url"]).path in (CARD_PATH, LEGACY_PATH)]
    data = {"url": f"{CARD_PATH}?v={version}", "res_type": "module"}
    if owned:
        if owned[0]["url"] != data["url"] or owned[0]["type"] != "module":
            await resources.async_update_item(owned[0]["id"], data)
        for duplicate in owned[1:]:
            await resources.async_delete_item(duplicate["id"])
    else:
        await resources.async_create_item(data)
