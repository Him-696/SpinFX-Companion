"""Start real Home Assistant Core against a disposable SpinFX loopback service.

Run with: python tests/ha_runtime.py
No devices or network discovery are needed.
"""

import asyncio
import copy
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

from aiohttp import ThreadedResolver, web
from aiohttp.test_utils import TestServer
from homeassistant import bootstrap, loader
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event


def room():
    return {
        "name": "Studio",
        "id": "main",
        "protocol": "wled",
        "configured": True,
        "native": False,
        "active": False,
        "brightness": 35,
        "effect": "Crossfire",
        "custom": False,
        "effects": ["Crossfire", "Energy"],
        "preset": None,
        "presets": ["Amber"],
        "state": "Stopped",
        "fps": None,
        "max_gap_ms": None,
        "latency_ms": None,
        "latency_state": "stopped",
    }


class Controller:
    def __init__(self):
        self.row = room()
        self.data = {
            "version": "1.4.0",
            "ready": True,
            "source": "Idle",
            "connected": False,
            "synced": False,
            "receiving": False,
            "outputs": [self.row],
        }
        self.calls = []
        self.block = False
        self.writes = []

    async def info(self, request):
        return web.json_response(
            {
                "name": "SpinFX Controller",
                "version": self.data["version"],
                "ready": True,
            }
        )

    async def read(self, request):
        self.calls.append("read")
        if self.block:
            raise web.HTTPServiceUnavailable
        return web.json_response(self.data)

    async def put(self, request):
        body = await request.json()
        assert request.match_info["id"] == "main"
        assert len(body) == 1
        self.writes.append(body)
        if body.get("preset") == "Beat + Bass":
            self.row.update(effect="Twin rails", custom=True)
        elif "preset" in body:
            self.row.update(effect="Energy", brightness=58)
        self.row.update(body)
        return web.json_response({"ok": True})

    def app(self):
        app = web.Application()
        app.add_routes(
            [
                web.get("/api/info", self.info),
                web.get("/api/companion", self.read),
                web.put("/api/companion/{id}", self.put),
            ]
        )
        return app


class LocalResolver(ThreadedResolver):
    """Keep HA's normal HTTP session without starting network discovery."""

    async def real_close(self):
        await self.close()


@patch("homeassistant.components.network.network.async_load_adapters", return_value=[])
@patch(
    "homeassistant.helpers.aiohttp_client._async_make_resolver",
    new=lambda hass: LocalResolver(),
)
async def setup(hass, url, _adapters, *, fake=None):
    hass.config.skip_pip = True
    loader.async_setup(hass)
    assert await bootstrap.async_from_config_dict({}, hass)
    await hass.async_start()
    await hass.async_block_till_done()
    flow = hass.config_entries.flow
    start = await flow.async_init("spinfx", context={"source": SOURCE_USER})
    assert start["type"] == FlowResultType.FORM, start
    invalid = await flow.async_configure(
        start["flow_id"], {"url": "http://localhost:8876/studio"}
    )
    assert invalid["errors"] == {"url": "invalid_url"}, invalid
    if fake:
        fake.data["version"] = "1.3.0"
        old = await flow.async_configure(start["flow_id"], {"url": url})
        assert old["errors"] == {"base": "upgrade_required"}, old
        fake.data["version"] = "1.4.0"
    configured = await flow.async_configure(start["flow_id"], {"url": url})
    assert configured["type"] == FlowResultType.CREATE_ENTRY, configured
    entry = configured["result"]
    await hass.async_block_till_done()
    assert entry.state == ConfigEntryState.LOADED, entry
    duplicate = await flow.async_init("spinfx", context={"source": SOURCE_USER})
    if duplicate["type"] == FlowResultType.FORM:
        duplicate = await flow.async_configure(duplicate["flow_id"], {"url": url})
    assert duplicate["type"] == FlowResultType.ABORT, duplicate
    assert duplicate["reason"] in {"already_configured", "single_instance_allowed"}, (
        duplicate
    )
    recon = await flow.async_init(
        "spinfx", context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    result = await flow.async_configure(recon["flow_id"], {"url": url})
    assert result["type"] == FlowResultType.ABORT, result
    assert result["reason"] == "reconfigure_successful", result
    await hass.async_block_till_done()
    print("Core loaded integration and handled duplicate setup and reconfigure.")
    return entry


async def exercise(hass, entry, fake):
    registry = er.async_get(hass)
    rows = er.async_entries_for_config_entry(registry, entry.entry_id)
    by_key = {
        row.unique_id.removeprefix(entry.entry_id + "_"): row.entity_id for row in rows
    }
    print("Entities", sorted(by_key.values()))
    assert len(rows) == 15, rows

    def value(key):
        return hass.states.get(by_key[key]).state

    async def command(key, name, **kwargs):
        domain = by_key[key].split(".")[0]
        await hass.services.async_call(
            domain, name, {"entity_id": by_key[key], **kwargs}, blocking=True
        )
        await hass.async_block_till_done()

    async def refresh():
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()

    def recorded_version():
        device = dr.async_get(hass).async_get_device_by_identifier(
            ("spinfx", entry.entry_id), entry.entry_id
        )
        assert device is not None
        return device.sw_version

    if fake:
        assert value("running_app_version") == recorded_version() == "1.4.0"
        fake.block = True
        await refresh()
        assert value("running_app_version") == "unavailable"
        assert recorded_version() == "1.4.0"
        fake.block = False
        for version in (
            "1.5.0-beta.1", "1.5.0-beta.2", "1.5.0-beta.1", "1.4.0", "1.5.0-beta.2"
        ):
            fake.data["version"] = version
            await refresh()
            assert value("running_app_version") == recorded_version() == version
        assert fake.writes == []
        print("App version, offline state, upgrade and rollback without reload passed.")

    assert value("output_main") == "off"
    assert value("input_source") == "Idle"
    await command("brightness_main", "set_value", value=43)
    assert float(value("brightness_main")) == 43
    await command("effect_main", "select_option", option="Energy")
    assert value("effect_main") == "Energy"
    await command("preset_main", "select_option", option="Amber")
    assert value("preset_main") == "Amber"
    assert float(value("brightness_main")) == 58
    assert value("output_main") == "off"
    await command("output_main", "turn_on")
    assert value("output_main") == "on"
    assert value("enabled_outputs") == "1"
    await command("output_main", "turn_off")
    assert value("output_main") == "off"
    print("Five entity commands applied and read back.")
    if fake:
        assert fake.writes == [
            {"brightness": 43},
            {"effect": "Energy"},
            {"preset": "Amber"},
            {"active": True},
            {"active": False},
        ]
        events = []
        unsubscribe = async_track_state_change_event(
            hass, [by_key["input_receiving"]], events.append
        )
        fake.data.update(source="Sendspin", connected=True, receiving=True, synced=True)
        fake.row.update(
            active=True,
            fps=58.7,
            latency_ms=38.1,
            latency_state="warning",
            state="Sending colour",
        )
        await refresh()
        unsubscribe()
        assert [
            (e.data["old_state"].state, e.data["new_state"].state) for e in events
        ] == [("off", "on")]
        assert value("input_source") == "Sendspin"
        assert all(
            value("input_" + k) == "on" for k in ("receiving", "connected", "synced")
        )
        assert value("latency_problem_main") == "on"
        assert float(value("ddp_output_main_fps")) == 58.7
        assert float(value("latency_main")) == 38.1
        assert value("current_state_main") == "Sending colour"
        fake.row.update(
            active=False,
            native=True,
            latency_state="idle",
            latency_ms=None,
            fps=None,
            state="WLED native",
        )
        await refresh()
        assert value("output_main") == "unavailable"
        assert value("latency_problem_main") == "unknown"
        assert value("ddp_output_main_fps") == "unknown"
        assert value("current_state_main") == "WLED native"
        # The app owns the mix. Companion recalls it by name, never by
        # reconstructing an input mask or changing the output switch.
        fake.row.update(native=False, presets=["Amber", "Beat + Bass"], preset="Amber")
        await refresh()
        await command("preset_main", "select_option", option="Beat + Bass")
        assert fake.writes[5:] == [{"preset": "Beat + Bass"}]
        assert value("preset_main") == "Beat + Bass"
        assert value("current_effect_main") == "Twin rails"
        assert value("effect_main") == "unknown"
        assert value("output_main") == "off"
        fake.row.update(
            native=False, preset=None, presets=[], effect="Energy", custom=True
        )
        await refresh()
        assert value("preset_main") == "unavailable"
        assert value("effect_main") == "unknown"
        assert value("current_effect_main") == "Energy"
        fake.data["outputs"].append(
            dict(
                copy.deepcopy(fake.row),
                id="hall",
                name="Hall",
                protocol="govee",
                configured=False,
            )
        )
        await refresh()
        assert len(er.async_entries_for_config_entry(registry, entry.entry_id)) == 24
        assert recorded_version() == "1.5.0-beta.2"
        fake.data["outputs"].pop(0)
        await refresh()
        assert value("output_main") == "unavailable"
        fake.data["outputs"] = [fake.row]
        await refresh()
        assert value("output_main") == "off"
        fake.block = True
        await refresh()
        assert value("input_source") == "unavailable"
        fake.block = False
        await refresh()
        assert value("input_source") == "Sendspin"
        print(
            "Telemetry, new and removed rooms, native mode, custom look, restart and recovery passed."
        )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    if fake:
        assert value("running_app_version") == recorded_version() == "1.5.0-beta.2"
    assert value("output_main") == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state == ConfigEntryState.NOT_LOADED, entry
    print("Reload and unload passed.")


async def main():
    controller = Controller()
    async with TestServer(controller.app()) as srv:
        url = str(srv.make_url("/"))
        with tempfile.TemporaryDirectory() as path:
            shutil.copytree(
                Path(__file__).resolve().parents[1] / "custom_components",
                Path(path) / "custom_components",
            )
            hass = HomeAssistant(path)
            try:
                entry = await setup(hass, url, fake=controller)
                await exercise(hass, entry, controller)
            finally:
                await hass.async_stop(force=True)


if __name__ == "__main__":
    asyncio.run(main())
