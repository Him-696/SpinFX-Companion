"""Source and output status using measured values supplied by SpinFX."""

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.const import EntityCategory, UnitOfTime

from .entity import OutputEntity, SpinFXEntity, register_outputs

PARALLEL_UPDATES = 0


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities(
        [
            InputSource(entry.runtime_data),
            EnabledOutputsSensor(entry.runtime_data),
            RunningAppVersion(entry.runtime_data),
        ]
    )
    register_outputs(
        entry,
        async_add_entities,
        lambda c, k: [
            OutputStatus(c, k, "state", "sender state", "mdi:access-point-network"),
            OutputStatus(c, k, "effect", "current look", "mdi:palette"),
            OutgoingRate(c, k),
            Latency(c, k),
        ],
    )


class RunningAppVersion(SpinFXEntity, SensorEntity):
    """Version reported by the local lighting engine, independent of Companion."""

    _attr_translation_key = "running_app_version"
    _attr_icon = "mdi:information-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator):
        super().__init__(coordinator, "running_app_version")

    @property
    def native_value(self):
        return self.coordinator.data.version


class EnabledOutputsSensor(SpinFXEntity, SensorEntity):
    _attr_translation_key = "enabled_outputs"
    _attr_icon = "mdi:led-strip"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator):
        super().__init__(coordinator, "enabled_outputs")

    @property
    def native_value(self):
        return sum(o.active for o in self.coordinator.data.outputs.values())


class InputSource(SpinFXEntity, SensorEntity):
    _attr_translation_key = "source"
    _attr_icon = "mdi:music-note"

    def __init__(self, coordinator):
        super().__init__(coordinator, "input_source")

    @property
    def native_value(self):
        return self.coordinator.data.source


class OutputStatus(OutputEntity, SensorEntity):
    """Current look includes Creator designs even when no preset matches."""

    def __init__(self, coordinator, ident, key, label, icon):
        super().__init__(coordinator, ident, f"current_{key}_{ident}", label)
        self.key = key
        self._attr_icon = icon

    @property
    def native_value(self):
        return getattr(self.output, self.key) if self.output else None

    @property
    def extra_state_attributes(self):
        if self.output and self.key == "state":
            return {
                "protocol": self.output.protocol,
                "configured": self.output.configured,
                "native": self.output.native,
            }
        return None


class OutgoingRate(OutputEntity, SensorEntity):
    _attr_icon = "mdi:speedometer"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = "frames/s"
    _attr_suggested_display_precision = 1
    _unrecorded_attributes = frozenset({"max_gap_ms"})

    def __init__(self, coordinator, ident):
        super().__init__(coordinator, ident, f"ddp_output_{ident}_fps", "outgoing rate")

    @property
    def native_value(self):
        return self.output.fps if self.output else None

    @property
    def extra_state_attributes(self):
        return {
            "virtual_id": self.identifier,
            "max_gap_ms": self.output.max_gap_ms if self.output else None,
        }


class Latency(OutputEntity, SensorEntity):
    _attr_icon = "mdi:timer-outline"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTime.MILLISECONDS
    _attr_suggested_display_precision = 1

    def __init__(self, coordinator, ident):
        super().__init__(coordinator, ident, f"latency_{ident}", "controller latency")

    @property
    def native_value(self):
        return self.output.latency_ms if self.output else None

    @property
    def available(self):
        return super().available and self.output.protocol == "wled"

    @property
    def extra_state_attributes(self):
        return {"measurement_state": self.output.latency_state} if self.output else None
