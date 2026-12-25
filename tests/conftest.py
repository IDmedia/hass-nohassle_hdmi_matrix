"""Fixtures for the HDMI matrix tests."""

from __future__ import annotations

from collections.abc import Generator
import re
from unittest.mock import patch

import pytest

from custom_components.nohassle_hdmi_matrix.api import MatrixError, MatrixNoReplyError


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable custom integrations in all tests."""
    return


class FakeMatrix:
    """A matrix with the first-generation web interface."""

    def __init__(self) -> None:
        self.routes = [0, 1, 2, 0, 0, 0, 0, 0]  # 0-based inputs per output
        self.online = True
        self.ignore_commands = False
        self.replies_to_commands = False

    async def get(self, client, path: str) -> str:
        if not self.online:
            raise MatrixError("offline")
        if path == "/AutoGetAllData":
            return "data=" + "&".join(str(r) for r in self.routes) + ";"
        if match := re.fullmatch(r"/@PORT(\d)=(\d)\.0", path):
            if not self.ignore_commands:
                self.routes[int(match[1]) - 1] = int(match[2]) - 1
            if not self.replies_to_commands:
                # Real matrices hang up without a reply.
                raise MatrixNoReplyError("no reply")
            return "ok"
        raise MatrixError("404")


@pytest.fixture
def matrix() -> Generator[FakeMatrix]:
    """Patch the client to talk to a fake matrix."""
    fake = FakeMatrix()

    async def _get(self, path):
        return await fake.get(self, path)

    with patch("custom_components.nohassle_hdmi_matrix.api.MatrixClient._get", _get):
        yield fake
