"""Connection, activity, synchronisation and confirmed controller warnings."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory

from .entity import OutputEntity, SpinFXEntity, register_outputs

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities(
        [
            SpinFXInput(entry.runtime_data, key)
            for key in ("connected", "receiving", "synced")
        ]
    )
    register_outputs(entry, async_add_entities, lambda c, k: [LatencyProblem(c, k)])


class SpinFXInput(SpinFXEntity, BinarySensorEntity):
    """States suitable for ordinary Home Assistant automation triggers."""

    def __init__(self, coordinator, key):
        super().__init__(coordinator, f"input_{key}")
        self.key = key
        self._attr_translation_key = key
        if key == "connected":
            self._attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
        elif key == "receiving":
            self._attr_icon = "mdi:waveform"
        else:
            self._attr_icon = "mdi:sync"

    @property
    def is_on(self):
        return getattr(self.coordinator.data, self.key)


class LatencyProblem(OutputEntity, BinarySensorEntity):
    """Use the engine's confirmed warning. No isolated network samples trigger this."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, ident):
        super().__init__(
            coordinator, ident, f"latency_problem_{ident}", "latency warning"
        )

    @property
    def is_on(self):
        if self.output and self.output.latency_state in {
            "warning",
            "normal",
            "confirming",
        }:
            return self.output.latency_state == "warning"
        return None

    @property
    def available(self):
        return super().available and self.output.protocol == "wled"
