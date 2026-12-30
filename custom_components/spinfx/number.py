"""Output look brightness as a percentage."""

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE
from homeassistant.exceptions import HomeAssistantError

from .entity import OutputControl, register_outputs

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    register_outputs(entry, async_add_entities, lambda c, k: [SpinFXBrightness(c, k)])


class SpinFXBrightness(OutputControl, NumberEntity):
    """Set look brightness without switching the output on."""

    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_icon = "mdi:brightness-6"
    _attr_mode = NumberMode.SLIDER

    def __init__(self, coordinator, ident):
        super().__init__(coordinator, ident, f"brightness_{ident}", "brightness")

    @property
    def native_value(self):
        return self.output.brightness if self.output else None

    async def async_set_native_value(self, value: float) -> None:
        if not 0 <= value <= 100 or int(value) != value:
            raise HomeAssistantError(
                "Choose a whole brightness percentage from 0 to 100."
            )
        await self.coordinator.async_change(self.identifier, "brightness", int(value))
