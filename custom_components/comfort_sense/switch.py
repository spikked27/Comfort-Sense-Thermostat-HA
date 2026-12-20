"""Overnight guest control, independent of the active heating preset."""
from homeassistant.components.switch import SwitchEntity
from homeassistant.exceptions import ServiceValidationError

from .const import DOMAIN
from .entity import ComfortSenseEntity


async def async_setup_entry(hass, entry, async_add_entities):
    runtime = hass.data[DOMAIN][entry.entry_id]
    if len(runtime.rooms) > 1:
        async_add_entities([GuestMode(runtime)])


class GuestMode(ComfortSenseEntity, SwitchEntity):
    _attr_icon = "mdi:bed-double-outline"

    def __init__(self, runtime):
        super().__init__(runtime, "guest_mode", "Guest mode")

    @property
    def is_on(self):
        return self.runtime.config["guest_mode"]

    @property
    def extra_state_attributes(self):
        cfg = self.runtime.config
        rooms = {r["id"]: r["name"] for r in self.runtime.rooms}
        return {"sleep_room": rooms.get(cfg["sleep_room"]),
                "guest_room": rooms.get(cfg["guest_room"]),
                "active": self.runtime.guest_active}

    async def async_turn_on(self, **kwargs):
        if not self.runtime.config["guest_room"]:
            raise ServiceValidationError(
                "Choose a Sleep room and a Guest room in Comfort Sense → Settings → Presets."
            )
        await self.runtime.configure({"guest_mode": True})

    async def async_turn_off(self, **kwargs):
        await self.runtime.configure({"guest_mode": False})
