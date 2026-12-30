"""Only offer looks supported on the selected physical layout."""

from homeassistant.components.select import SelectEntity

from .entity import OutputControl, register_outputs

PARALLEL_UPDATES = 1


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    register_outputs(
        entry,
        async_add_entities,
        lambda c, k: [SpinFXSelect(c, k, "effect"), SpinFXSelect(c, k, "preset")],
    )


class SpinFXSelect(OutputControl, SelectEntity):
    """Separate reusable saved presets from built-in effects."""

    def __init__(self, coordinator, ident, kind):
        super().__init__(coordinator, ident, f"{kind}_{ident}", kind)
        self.kind = kind
        self._attr_icon = "mdi:palette" if kind == "effect" else "mdi:bookmark-multiple"

    @property
    def options(self):
        if not self.output:
            return []
        return list(
            self.output.effects if self.kind == "effect" else self.output.presets
        )

    @property
    def current_option(self):
        if not self.output:
            return None
        if self.kind == "preset":
            return self.output.preset
        if self.output.custom or self.output.effect not in self.output.effects:
            return None
        return self.output.effect

    @property
    def available(self):
        return super().available and bool(self.options)

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_change(self.identifier, self.kind, option)
