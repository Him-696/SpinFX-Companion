"""Control the sender for each SpinFX output."""

from homeassistant.components.switch import SwitchEntity

from .entity import OutputControl, register_outputs

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    register_outputs(entry, async_add_entities, lambda c, k: [SpinFXOutputSwitch(c, k)])


class SpinFXOutputSwitch(OutputControl, SwitchEntity):
    """Sending enabled, independent of audio availability and physical power."""

    _attr_icon = "mdi:led-strip-variant"

    def __init__(self, coordinator, identifier):
        super().__init__(coordinator, identifier, f"output_{identifier}")

    @property
    def is_on(self):
        return self.output.active if self.output else None

    @property
    def extra_state_attributes(self):
        return {
            "virtual_id": self.identifier,
            "effect": self.output.effect if self.output else None,
            "configured": bool(self.output and self.output.configured),
            "globally_paused": False,
        }

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_change(self.identifier, "active", True)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_change(self.identifier, "active", False)
