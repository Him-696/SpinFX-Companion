"""Validate a local SpinFX address and create or update its config entry."""

import probatio as schema
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_URL
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import OldEngine, SpinFXClient, SpinFXError, normalize_url
from .const import DEFAULT_URL, DOMAIN


class SpinFXConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        return await self._configure("user", user_input, DEFAULT_URL)

    async def async_step_reconfigure(self, user_input=None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        return await self._configure("reconfigure", user_input, entry.data[CONF_URL])

    async def _configure(self, step, user_input, default) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            default = user_input[CONF_URL]
            try:
                base_url = normalize_url(default)
                client = SpinFXClient(async_get_clientsession(self.hass), base_url)
                await client.identify()
                await client.snapshot()
            except (TypeError, ValueError):
                errors[CONF_URL] = "invalid_url"
            except OldEngine:
                errors["base"] = "upgrade_required"
            except SpinFXError:
                errors["base"] = "cannot_connect"
            else:
                data = {CONF_URL: base_url}
                self._async_abort_entries_match()
                if step == "reconfigure":
                    return self.async_update_reload_and_abort(
                        self._get_reconfigure_entry(), data=data
                    )
                return self.async_create_entry(title="SpinFX", data=data)
        return self.async_show_form(
            step_id=step,
            data_schema=schema.Schema(
                {schema.Required(CONF_URL, default=default): str}
            ),
            errors=errors,
        )
