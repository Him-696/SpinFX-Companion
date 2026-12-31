"""One shared poll and serialised commands across every platform."""

import asyncio
import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError, HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import OldEngine, Snapshot, SpinFXClient, SpinFXError
from .const import DOMAIN


class SpinFXCoordinator(DataUpdateCoordinator[Snapshot]):
    """Keep entity state in sync with Studio even when the app is edited elsewhere."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: SpinFXClient):
        super().__init__(
            hass,
            logging.getLogger(__name__),
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=5),
            always_update=False,
        )
        self.client = client
        self.entry_id = entry.entry_id
        self._write_lock = asyncio.Lock()
        self.device = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="SpinFX",
            model="SpinFX lighting engine",
        )

    async def _async_setup(self) -> None:
        try:
            await self.client.identify()
        except OldEngine as err:
            raise ConfigEntryError(str(err)) from err
        except SpinFXError as err:
            raise UpdateFailed(str(err)) from err
        # Remove the legacy local-only shortcut. The repository app has its own
        # Supervisor identity. Open either through Home Assistant's Apps panel.
        registry = dr.async_get(self.hass)
        device = registry.async_get_device_by_identifier(
            (DOMAIN, self.entry_id), self.entry_id
        )
        if device and device.configuration_url == "homeassistant://app/local_spinfx":
            registry.async_update_device(device.id, configuration_url=None)

    async def _async_update_data(self) -> Snapshot:
        try:
            snapshot = await self.client.snapshot()
        except SpinFXError as err:
            raise UpdateFailed(str(err)) from err
        # The app can restart on a new build without reloading this integration.
        # Keep the last confirmed device version during an outage. New entities
        # also need the current version when another output is discovered.
        if self.device.get("sw_version") != snapshot.version:
            registry = dr.async_get(self.hass)
            device = registry.async_get_device_by_identifier(
                (DOMAIN, self.entry_id), self.entry_id
            )
            if device and device.sw_version != snapshot.version:
                registry.async_update_device(device.id, sw_version=snapshot.version)
            self.device["sw_version"] = snapshot.version
        return snapshot

    async def async_change(self, ident: str, key: str, value: object) -> None:
        """Write a single setting and fetch the effective state, including preset side effects."""
        async with self._write_lock:
            output = self.data.outputs.get(ident)
            if not self.last_update_success or output is None:
                raise HomeAssistantError(
                    "SpinFX output unavailable. Check the app and the output."
                )
            try:
                await self.client.set_value(output, key, value)
            except SpinFXError as err:
                await self.async_refresh()
                raise HomeAssistantError(str(err)) from err
            await self.async_refresh()
            if not self.last_update_success:
                raise HomeAssistantError(
                    "SpinFX accepted the change but the updated state is unavailable."
                )
