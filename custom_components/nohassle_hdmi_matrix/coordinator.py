"""Data update coordinator for the No Hassle AV HDMI Matrix integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import MatrixClient, MatrixError
from .const import SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)

type MatrixConfigEntry = ConfigEntry[MatrixCoordinator]


class MatrixCoordinator(DataUpdateCoordinator[dict[int, int]]):
    """Polls the routing of the matrix: zone -> source."""

    config_entry: MatrixConfigEntry

    def __init__(
        self, hass: HomeAssistant, entry: MatrixConfigEntry, client: MatrixClient
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"HDMI matrix {client.host}",
            update_interval=SCAN_INTERVAL,
        )
        self.client = client
        # The zone entities, for the media_player.hdmi_matrix_set_zone service.
        self.zone_entities: list = []

    async def _async_update_data(self) -> dict[int, int]:
        try:
            return await self.client.async_get_routes()
        except MatrixError as err:
            raise UpdateFailed(str(err)) from err
