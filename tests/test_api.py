"""Tests for the client, against a real HTTP connection."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
import re
from unittest.mock import patch

import aiohttp
import pytest

from custom_components.nohassle_hdmi_matrix.api import MatrixClient, MatrixError


class MatrixServer:
    """First-generation firmware: hangs up on commands without a reply."""

    def __init__(self) -> None:
        self.routes = [0] * 8
        self.ignore_commands = False
        self.stale_reads = 0
        self.pending: tuple[int, int] | None = None

    async def handle(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        """Answer one request and close the connection."""
        path = (await reader.readuntil(b"\r\n\r\n")).split()[1].decode()
        if match := re.fullmatch(r"/@PORT(\d)=(\d)\.0", path):
            if not self.ignore_commands:
                self.pending = (int(match[1]) - 1, int(match[2]) - 1)
        elif path == "/AutoGetAllData":
            if self.pending and self.stale_reads == 0:
                self.routes[self.pending[0]] = self.pending[1]
                self.pending = None
            elif self.pending:
                self.stale_reads -= 1
            body = "0E=x&" + "&".join(str(r) for r in self.routes) + "&"
            writer.write(
                f"HTTP/1.1 200 OK\r\nContent-Length:{len(body)}\r\n\r\n{body}".encode()
            )
            await writer.drain()
        writer.close()


@pytest.fixture
async def server(socket_enabled) -> AsyncGenerator[tuple[MatrixServer, MatrixClient]]:
    """Run a matrix on localhost, with a client connected to it."""
    matrix = MatrixServer()
    tcp = await asyncio.start_server(matrix.handle, "127.0.0.1", 0)
    port = tcp.sockets[0].getsockname()[1]
    with patch("custom_components.nohassle_hdmi_matrix.api.VERIFY_DELAY", 0):
        async with aiohttp.ClientSession() as session:
            yield matrix, MatrixClient(session, f"127.0.0.1:{port}")
    tcp.close()


async def test_switch_without_reply(server) -> None:
    """A hang-up is fine when the matrix did switch."""
    matrix, client = server
    await client.async_set_route(1, 2)
    assert matrix.routes[0] == 1


async def test_switch_takes_effect_late(server) -> None:
    """The routing may take a moment to change."""
    matrix, client = server
    matrix.stale_reads = 2
    await client.async_set_route(1, 2)
    assert matrix.routes[0] == 1


async def test_switch_failed(server) -> None:
    """A command that has no effect is still an error."""
    matrix, client = server
    matrix.ignore_commands = True
    with pytest.raises(MatrixError, match="shows input 1 instead of 2"):
        await client.async_set_route(1, 2)
