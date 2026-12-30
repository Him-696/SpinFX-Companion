"""Home Assistant companion for a local SpinFX installation."""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_URL, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryError
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SpinFXClient
from .coordinator import SpinFXCoordinator

PLATFORMS = (
    Platform.BINARY_SENSOR,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Use existing 0.9.x local entries without changing their entity identifiers."""
    try:
        client = SpinFXClient(async_get_clientsession(hass), entry.data[CONF_URL])
    except (ValueError, KeyError) as err:
        raise ConfigEntryError("Reconfigure SpinFX using its local address.") from err
    coordinator = SpinFXCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Remove all listeners and entities for this instance."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
