"""The local SpinFX 1.4 companion API. No audio or full project requests."""

from __future__ import annotations

import re
from dataclasses import dataclass
from math import isfinite
from urllib.parse import quote

from aiohttp import ClientError, ClientSession, ClientTimeout
from yarl import URL


class SpinFXError(Exception):
    """No controller reply or an invalid response."""


class OldEngine(SpinFXError):
    """An engine without the 1.4 companion contract."""


def normalize_url(value: str) -> str:
    """Restrict the uncredentialed local API to the host running Core."""
    if not isinstance(value, str):
        raise TypeError
    url = URL(value.strip())
    if (
        url.scheme != "http"
        or url.host not in {"localhost", "127.0.0.1"}
        or not url.port
        or url.user is not None
        or url.password is not None
        or url.path != "/"
        or url.query_string
        or url.fragment
    ):
        raise ValueError("Use the local SpinFX address, normally http://127.0.0.1:8876")
    return str(url.with_host("127.0.0.1").origin())


@dataclass(frozen=True, slots=True)
class Output:
    """A stable output identity and the current look and telemetry."""

    id: str
    name: str
    protocol: str
    configured: bool
    native: bool
    active: bool
    brightness: int
    effect: str
    custom: bool
    effects: tuple[str, ...]
    preset: str | None
    presets: tuple[str, ...]
    state: str
    fps: float | None
    max_gap_ms: float | None
    latency_ms: float | None
    latency_state: str

    @property
    def controllable(self) -> bool:
        return self.configured and not self.native


@dataclass(frozen=True, slots=True)
class Snapshot:
    """Immutable rows from a single engine read."""

    version: str
    source: str
    connected: bool
    synced: bool
    receiving: bool
    outputs: dict[str, Output]


def _measurement(row: dict, key: str) -> float | None:
    value = row.get(key)
    if type(value) in (float, int) and 0 <= value <= 1e12 and isfinite(value):
        return float(value)
    return None


def _flag(row: dict, key: str) -> bool:
    if type(value := row.get(key)) is not bool:
        raise SpinFXError(f"Invalid {key} flag.")
    return value


def _text(value: object) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 255:
        raise SpinFXError("Invalid name or state.")
    return value


def _choices(row: dict, key: str) -> tuple[str, ...]:
    if not isinstance(values := row.get(key), list):
        raise SpinFXError(f"Invalid {key} list.")
    return tuple(dict.fromkeys(_text(value) for value in values))


def _identifier(value: object) -> str:
    ident = _text(value)
    if ident in (".", "..") or "/" in ident or "\\" in ident:
        raise SpinFXError("Invalid output ID.")
    return ident


def _version(row: dict) -> str:
    version = _text(row.get("version"))
    match = re.match(r"^(\d+)\.(\d+)\.", version)
    if not match:
        raise SpinFXError("Unrecognised SpinFX version.")
    if tuple(map(int, match.groups())) < (1, 4):
        raise OldEngine("Update the SpinFX app to 1.4.0 or newer.")
    return version


def _output(row: dict) -> Output:
    if not isinstance(row, dict):
        raise SpinFXError("Invalid output record.")
    brightness = row.get("brightness")
    if type(brightness) is not int or not 0 <= brightness <= 100:
        raise SpinFXError("Invalid brightness.")
    if row.get("protocol") not in ("wled", "govee"):
        raise SpinFXError("Unknown output protocol.")
    presets = _choices(row, "presets")
    preset = row.get("preset")
    if preset is not None and preset not in presets:
        raise SpinFXError("Unknown active preset.")
    return Output(
        id=_identifier(row.get("id")),
        name=_text(row.get("name")),
        protocol=row["protocol"],
        configured=_flag(row, "configured"),
        native=_flag(row, "native"),
        active=_flag(row, "active"),
        brightness=brightness,
        effect=_text(row.get("effect")),
        custom=_flag(row, "custom"),
        effects=_choices(row, "effects"),
        preset=preset,
        presets=presets,
        state=_text(row.get("state")),
        fps=_measurement(row, "fps"),
        max_gap_ms=_measurement(row, "max_gap_ms"),
        latency_ms=_measurement(row, "latency_ms"),
        latency_state=_text(row.get("latency_state")),
    )


def parse_snapshot(data: dict) -> Snapshot:
    """Never mistake an invalid reading for a stopped controller."""
    if not isinstance(data, dict) or not _flag(data, "ready"):
        raise SpinFXError("SpinFX renderer unavailable.")
    if not isinstance(rows := data.get("outputs"), list):
        raise SpinFXError("Missing output list.")
    outputs = {}
    for row in rows:
        output = _output(row)
        if output.id in outputs:
            raise SpinFXError("Duplicate output ID.")
        outputs[output.id] = output
    return Snapshot(
        version=_version(data),
        source=_text(data.get("source")),
        connected=_flag(data, "connected"),
        synced=_flag(data, "synced"),
        receiving=_flag(data, "receiving"),
        outputs=outputs,
    )


class SpinFXClient:
    """Reuse Home Assistant's HTTP session. Each write changes one value."""

    def __init__(self, session: ClientSession, base_url: str):
        self.session = session
        self.base_url = normalize_url(base_url)

    async def _request(self, path: str, body: dict | None = None) -> dict:
        try:
            async with self.session.request(
                "GET" if body is None else "PUT",
                self.base_url + path,
                json=body,
                timeout=ClientTimeout(total=4),
                allow_redirects=False,
            ) as response:
                if response.status != 200:
                    if response.status == 409:
                        raise SpinFXError(
                            "Output locked or unconfigured. Check Outputs in SpinFX."
                        )
                    raise SpinFXError(
                        f"SpinFX returned HTTP {response.status}. Check the output and refresh."
                    )
                result = await response.json()
        except (ClientError, TimeoutError, ValueError) as err:
            raise SpinFXError(
                "Start the local SpinFX app and check its address."
            ) from err
        if not isinstance(result, dict):
            raise SpinFXError("Unexpected response from SpinFX.")
        return result

    async def identify(self) -> str:
        data = await self._request("/api/info")
        if data.get("name") != "SpinFX Controller":
            raise SpinFXError("Expected the SpinFX app.")
        return _version(data)

    async def snapshot(self) -> Snapshot:
        return parse_snapshot(await self._request("/api/companion"))

    async def set_value(self, output: Output, key: str, value: object) -> None:
        if not output.controllable:
            raise SpinFXError("Configure an output and release WLED native mode first.")
        match key:
            case "active":
                valid = type(value) is bool
            case "brightness":
                valid = type(value) is int and 0 <= value <= 100
            case "effect":
                valid = value in output.effects
            case "preset":
                valid = value in output.presets
            case _:
                valid = False
        if not valid:
            raise SpinFXError("Choose a supported value for this output.")
        data = await self._request(
            "/api/companion/" + quote(_identifier(output.id), safe=""), {key: value}
        )
        if data.get("ok") is not True:
            raise SpinFXError("SpinFX did not confirm the change.")
