"""Stable entities with dynamic discovery of new SpinFX outputs."""

from homeassistant.core import callback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import Output
from .coordinator import SpinFXCoordinator


class SpinFXEntity(CoordinatorEntity[SpinFXCoordinator]):
    """Associate all outputs with the local controller device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: SpinFXCoordinator, key: str):
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry_id}_{key}"
        self._attr_device_info = coordinator.device


class OutputEntity(SpinFXEntity):
    """Address a room by its immutable ID, including after a rename."""

    def __init__(self, coordinator, ident, key, label=""):
        super().__init__(coordinator, key)
        self.identifier = ident
        self._label = label
        self._original_name = coordinator.data.outputs[ident].name

    @property
    def output(self) -> Output | None:
        return self.coordinator.data.outputs.get(self.identifier)

    @property
    def name(self):
        name = self.output.name if self.output else self._original_name
        return f"{name} {self._label}".strip()

    @property
    def available(self):
        return super().available and self.output is not None


class OutputControl(OutputEntity):
    """Protect unconfigured destinations and native WLED reservations."""

    @property
    def available(self):
        return super().available and self.output.controllable


@callback
def register_outputs(entry, async_add_entities, build):
    """Add each output once. Deleted outputs become unavailable and retain their IDs."""
    coordinator = entry.runtime_data
    known = set()

    @callback
    def discover():
        new = coordinator.data.outputs.keys() - known
        if new:
            known.update(new)
            async_add_entities(
                [obj for key in sorted(new) for obj in build(coordinator, key)]
            )

    discover()
    entry.async_on_unload(coordinator.async_add_listener(discover))
