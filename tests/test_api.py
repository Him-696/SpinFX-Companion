"""SpinFX Companion data contract and local transport tests."""

import json
import unittest
from copy import deepcopy
from pathlib import Path

from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer
from ha_runtime import Controller, room

from custom_components.spinfx.api import (
    OldEngine,
    SpinFXClient,
    SpinFXError,
    normalize_url,
    parse_snapshot,
)


class Contract(unittest.TestCase):
    def setUp(self):
        self.payload = Controller().data
        self.row = self.payload["outputs"][0]

    def test_local_addresses(self):
        self.assertEqual(
            normalize_url(" http://localhost:8876/ "), "http://127.0.0.1:8876"
        )
        self.assertEqual(
            normalize_url("http://127.0.0.1:8888"), "http://127.0.0.1:8888"
        )

    def test_non_local_or_ambiguous_addresses(self):
        for url in (
            "localhost",
            "https://localhost",
            "http://example.org",
            "http://localhost:0",
            "http://user@localhost",
            "http://127.0.0.1/ingress",
            "http://localhost?local=1",
            "http://localhost#path",
            "http://localhost:99999",
            None,
        ):
            with self.subTest(url=url), self.assertRaises((TypeError, ValueError)):
                normalize_url(url)

    def test_unavailable_engine(self):
        for invalid in (
            {"ready": False},
            {"connected": 1},
            {"synced": "no"},
            {"outputs": {}},
            {"outputs": [None]},
            {"source": " "},
            {"version": "invalid"},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(SpinFXError):
                parse_snapshot({**self.payload, **invalid})
        with self.assertRaises(OldEngine):
            parse_snapshot({**self.payload, "version": "1.3.0"})

    def test_empty_project(self):
        self.payload["outputs"] = []
        self.assertEqual(parse_snapshot(self.payload).outputs, {})

    def test_missing_measurement_never_implies_zero(self):
        for invalid in (-1, "0", None, True, float("inf"), float("nan")):
            self.row.update(fps=invalid, max_gap_ms=invalid, latency_ms=invalid)
            output = parse_snapshot(self.payload).outputs["main"]
            self.assertEqual(
                (output.fps, output.max_gap_ms, output.latency_ms), (None, None, None)
            )
        self.row.update(fps=0, latency_ms=0.2)
        output = parse_snapshot(self.payload).outputs["main"]
        self.assertEqual((output.fps, output.latency_ms), (0.0, 0.2))

    def test_duplicate_identity_rejected(self):
        self.payload["outputs"].append(deepcopy(self.row))
        with self.assertRaises(SpinFXError):
            parse_snapshot(self.payload)
        self.payload["outputs"][1].update(id="hall", protocol="govee")
        self.assertEqual(set(parse_snapshot(self.payload).outputs), {"main", "hall"})

    def test_snapshot_not_aliased(self):
        self.row.update(preset="Amber", custom=True)
        output = parse_snapshot(self.payload).outputs["main"]
        self.row["presets"].append("Night")
        self.assertEqual(output.presets, ("Amber",))
        self.assertEqual(output.preset, "Amber")
        self.assertTrue(output.custom)

    def test_incompatible_room_raises(self):
        for invalid in (
            {"id": ".."},
            {"id": "a/b"},
            {"brightness": 101},
            {"brightness": True},
            {"active": None},
            {"custom": []},
            {"preset": "Unknown"},
            {"name": ""},
            {"effects": None},
            {"effects": [None]},
            {"protocol": "unknown"},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(SpinFXError):
                parse_snapshot({**self.payload, "outputs": [{**self.row, **invalid}]})

    def test_registered_metadata(self):
        root = Path(__file__).resolve().parents[1]
        folder = root / "custom_components" / "spinfx"
        manifest = json.loads((folder / "manifest.json").read_text())
        self.assertEqual(manifest["domain"], folder.name)
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+(?:-[\w.-]+)?$")
        self.assertIn(f'SpinFX Companion {manifest["version"]}', (root / "README.md").read_text())
        self.assertTrue(manifest["single_config_entry"])
        self.assertEqual(
            manifest["name"], json.loads((root / "hacs.json").read_text())["name"]
        )
        self.assertEqual(
            json.loads((folder / "strings.json").read_text()),
            json.loads((folder / "translations/en.json").read_text()),
        )
        self.assertEqual(
            (folder / "brand/icon.png").read_bytes()[:8], b"\x89PNG\r\n\x1a\n"
        )


class Transport(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.engine = Controller()
        self.server = TestServer(self.engine.app())
        await self.server.start_server()
        self.addAsyncCleanup(self.server.close)
        self.session = ClientSession()
        self.addAsyncCleanup(self.session.close)
        self.client = SpinFXClient(self.session, str(self.server.make_url("/")))

    async def test_valid_calls(self):
        self.assertEqual(await self.client.identify(), "1.4.0")
        row = (await self.client.snapshot()).outputs["main"]
        await self.client.set_value(row, "active", True)
        self.assertTrue((await self.client.snapshot()).outputs["main"].active)
        self.assertEqual(self.engine.writes, [{"active": True}])

    async def test_bad_version(self):
        self.engine.data["version"] = "0.9.2"
        with self.assertRaises(OldEngine):
            await self.client.identify()

    async def test_engine_version_survives_upgrade_and_rollback(self):
        for version in (
            "1.4.0", "1.5.0-beta.1", "1.5.0-beta.2", "1.5.0-beta.1", "1.4.0"
        ):
            self.engine.data["version"] = version
            self.assertEqual(await self.client.identify(), version)
            self.assertEqual((await self.client.snapshot()).version, version)
        self.assertEqual(self.engine.writes, [])

    async def test_beta_two_creator_preset_is_recalled_by_name_only(self):
        self.engine.data["version"] = "1.5.0-beta.2"
        self.engine.row["presets"].append("Beat + Bass")
        row = (await self.client.snapshot()).outputs["main"]
        await self.client.set_value(row, "preset", "Beat + Bass")
        updated = (await self.client.snapshot()).outputs["main"]
        self.assertEqual(self.engine.writes, [{"preset": "Beat + Bass"}])
        self.assertTrue(updated.custom)
        self.assertEqual(updated.effect, "Twin rails")
        self.assertEqual(updated.preset, "Beat + Bass")
        self.assertEqual(updated.brightness, row.brightness)
        self.assertFalse(updated.active)

    async def test_no_unsupported_writes(self):
        row = (await self.client.snapshot()).outputs["main"]
        for key, value in (
            ("active", 1),
            ("brightness", 1.1),
            ("brightness", True),
            ("brightness", 101),
            ("effect", "Unknown"),
            ("preset", "Unknown"),
            ("host", "localhost"),
        ):
            with self.subTest(key=key, value=value), self.assertRaises(SpinFXError):
                await self.client.set_value(row, key, value)
        for change in ({"native": True}, {"configured": False}):
            self.engine.row.update({**room(), **change})
            locked = (await self.client.snapshot()).outputs["main"]
            with self.assertRaises(SpinFXError):
                await self.client.set_value(locked, "active", True)
        self.assertEqual(self.engine.writes, [])

    async def test_offline_and_recovery(self):
        self.engine.block = True
        with self.assertRaises(SpinFXError):
            await self.client.snapshot()
        self.engine.block = False
        self.assertTrue((await self.client.snapshot()).outputs)

    async def test_unconfirmed_and_locked_writes(self):
        async def reject(request):
            if "active" in await request.json():
                raise web.HTTPConflict()
            return web.json_response({"ok": False})

        service = web.Application()
        service.router.add_put("/api/companion/main", reject)
        row = (await self.client.snapshot()).outputs["main"]
        async with TestServer(service) as server:
            client = SpinFXClient(self.session, str(server.make_url("/")))
            with self.assertRaisesRegex(SpinFXError, "locked"):
                await client.set_value(row, "active", True)
            with self.assertRaisesRegex(SpinFXError, "confirm"):
                await client.set_value(row, "brightness", 32)

    async def test_never_follow_redirects(self):
        async def redirect(request):
            raise web.HTTPFound(location=str(self.server.make_url("/api/companion")))

        app = web.Application()
        app.router.add_get("/api/companion", redirect)
        async with TestServer(app) as server:
            client = SpinFXClient(self.session, str(server.make_url("/")))
            with self.assertRaises(SpinFXError):
                await client.snapshot()
        self.assertEqual(self.engine.calls, [])
