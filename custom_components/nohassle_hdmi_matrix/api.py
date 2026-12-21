"""Client for the web interface of No Hassle AV HDMI matrices.

Two firmware generations exist, with different web interfaces:

1. GET /AutoGetAllData returns the routing; GET /@PORT<out>=<in>.0 switches.
2. GET /cgi-bin/query returns JSON with "SwitchStatus"; switching sends a hex
   command to /cgi-bin/submit.
"""

from __future__ import annotations

import asyncio
import json
import logging

import aiohttp
from yarl import URL

from .const import MAX_PORTS

_LOGGER = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=5)


class MatrixError(Exception):
    """The matrix could not be reached or answered unexpectedly."""


class MatrixClient:
    """Client for one HDMI matrix."""

    def __init__(self, session: aiohttp.ClientSession, host: str) -> None:
        """Initialize the client."""
        self._session = session
        self.host = host
        self.api_mode: int | None = None
        self._lock = asyncio.Lock()

    async def _get(self, path: str) -> str:
        # The commands contain characters (!, parentheses, commas) that must be
        # sent exactly as they are.
        url = URL(f"http://{self.host}{path}", encoded=True)
        try:
            async with self._session.get(url, timeout=TIMEOUT) as resp:
                resp.raise_for_status()
                return await resp.text(errors="replace")
        except (aiohttp.ClientError, TimeoutError) as err:
            raise MatrixError(f"Error talking to {self.host}: {err!r}") from err

    async def async_detect(self) -> int:
        """Find out which web interface the matrix has."""
        for mode, path in (
            (1, "/AutoGetAllData"),
            (2, "/cgi-bin/submit?cmd=getpage2!"),
        ):
            try:
                await self._get(path)
            except MatrixError:
                continue
            self.api_mode = mode
            return mode
        raise MatrixError(f"No HDMI matrix found at {self.host}")

    async def async_get_routes(self) -> dict[int, int]:
        """Return the input (source) shown on each output (zone), 1-based."""
        if self.api_mode is None:
            await self.async_detect()
        async with self._lock:
            if self.api_mode == 1:
                text = await self._get("/AutoGetAllData")
                try:
                    inputs = [int(i) + 1 for i in text[-16:-1].split("&")]
                except ValueError as err:
                    raise MatrixError(f"Unexpected answer: {text!r}") from err
            else:
                await self._get("/cgi-bin/submit?cmd=getpage2!")
                text = await self._get("/cgi-bin/query")
                try:
                    inputs = [int(i) for i in json.loads(text)["SwitchStatus"]]
                except (ValueError, KeyError, TypeError) as err:
                    raise MatrixError(f"Unexpected answer: {text!r}") from err
        return {zone: source for zone, source in enumerate(inputs[:MAX_PORTS], start=1)}

    async def async_set_route(self, zone: int, source: int) -> None:
        """Show an input (source) on an output (zone)."""
        if self.api_mode is None:
            await self.async_detect()
        _LOGGER.debug("Setting zone %d to source %d", zone, source)
        async with self._lock:
            if self.api_mode == 1:
                await self._get(f"/@PORT{zone}={source}.0")
            else:
                flag = format(0xFB - (source + zone), "x")
                await self._get(
                    "/cgi-bin/submit?cmd=hex(a5,5b,02,03,"
                    f"{source:02},00,{zone:02},00,00,00,00,00,{flag})"
                )
