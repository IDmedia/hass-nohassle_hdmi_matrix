"""Constants for the No Hassle AV HDMI Matrix integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "nohassle_hdmi_matrix"
MANUFACTURER: Final = "No Hassle AV"
MODEL: Final = "HDMI Matrix"

CONF_ZONES: Final = "zones"
CONF_SOURCES: Final = "sources"

# The matrix has 8 inputs (sources) and 8 outputs (zones).
MAX_PORTS: Final = 8

SCAN_INTERVAL: Final = timedelta(seconds=10)

# Kept from the YAML version: media_player.hdmi_matrix_set_zone.
SERVICE_SET_ZONE: Final = "hdmi_matrix_set_zone"
ATTR_SOURCE: Final = "source"
