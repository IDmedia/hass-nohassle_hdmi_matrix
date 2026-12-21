"""Media player entities (one per zone) of the HDMI matrix."""

from __future__ import annotations

import logging

from homeassistant.components.media_player import (
    PLATFORM_SCHEMA as MEDIA_PLAYER_PLATFORM_SCHEMA,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import SOURCE_IMPORT
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import DOMAIN as HOMEASSISTANT_DOMAIN, HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    issue_registry as ir,
)
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import (
    AddConfigEntryEntitiesCallback,
    AddEntitiesCallback,
)
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.helpers.update_coordinator import CoordinatorEntity
import voluptuous as vol

from .api import MatrixError
from .const import CONF_SOURCES, CONF_ZONES, DOMAIN, MAX_PORTS
from .coordinator import MatrixConfigEntry, MatrixCoordinator

_LOGGER = logging.getLogger(__name__)

MANUFACTURER = "No Hassle AV"
MODEL = "HDMI Matrix"

PORT_IDS = vol.All(vol.Coerce(int), vol.Range(min=1, max=MAX_PORTS))
NAME_SCHEMA = vol.Schema({vol.Required(CONF_NAME): cv.string})

# Only used to import a YAML setup into a config entry.
PLATFORM_SCHEMA = MEDIA_PLAYER_PLATFORM_SCHEMA.extend(
    {
        vol.Required(CONF_HOST): cv.string,
        vol.Required(CONF_ZONES): vol.Schema({PORT_IDS: NAME_SCHEMA}),
        vol.Required(CONF_SOURCES): vol.Schema({PORT_IDS: NAME_SCHEMA}),
    }
)


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Import a YAML setup into a config entry."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_IMPORT}, data=dict(config)
    )
    if (
        result["type"] is FlowResultType.CREATE_ENTRY
        or result.get("reason") == "already_configured"
    ):
        ir.async_create_issue(
            hass,
            HOMEASSISTANT_DOMAIN,
            f"deprecated_yaml_{DOMAIN}",
            is_fixable=False,
            issue_domain=DOMAIN,
            severity=ir.IssueSeverity.WARNING,
            translation_key="deprecated_yaml",
            translation_placeholders={
                "domain": DOMAIN,
                "integration_title": "No Hassle AV HDMI Matrix",
            },
        )
    else:
        _LOGGER.warning("Could not import the YAML setup of %s: %s", DOMAIN, result)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MatrixConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up one media player per zone."""
    coordinator = entry.runtime_data
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        manufacturer=MANUFACTURER,
        model=MODEL,
        name=entry.title,
        configuration_url=f"http://{coordinator.client.host}",
    )
    sources = {int(k): v for k, v in entry.options[CONF_SOURCES].items()}
    entities = [
        HdmiMatrixZone(coordinator, entry, int(zone), name, sources)
        for zone, name in sorted(
            entry.options[CONF_ZONES].items(), key=lambda i: int(i[0])
        )
    ]
    coordinator.zone_entities = entities
    async_add_entities(entities)


class HdmiMatrixZone(CoordinatorEntity[MatrixCoordinator], MediaPlayerEntity):
    """One output (zone) of the matrix."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_supported_features = MediaPlayerEntityFeature.SELECT_SOURCE

    def __init__(
        self,
        coordinator: MatrixCoordinator,
        entry: MatrixConfigEntry,
        zone: int,
        zone_name: str,
        sources: dict[int, str],
    ) -> None:
        """Initialize the zone."""
        super().__init__(coordinator)
        self._zone = zone
        self._sources = sources
        self._source_ids = {name: port for port, name in sources.items()}
        self._attr_source_list = [sources[port] for port in sorted(sources)]
        self._attr_unique_id = f"{entry.entry_id}_zone_{zone}"
        # Each zone is a device of its own, so its entity keeps the name (and
        # entity id) it had in the YAML version.
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._attr_unique_id)},
            name=zone_name,
            manufacturer=MANUFACTURER,
            model=f"{MODEL} output {zone}",
            via_device=(DOMAIN, entry.entry_id),
        )

    @property
    def state(self) -> MediaPlayerState:
        """The zone is on while the matrix answers."""
        return MediaPlayerState.ON

    @property
    def source(self) -> str | None:
        """Return the source shown on this zone."""
        return self._sources.get(self.coordinator.data.get(self._zone, 0))

    @property
    def media_title(self) -> str | None:
        """Return the current source as media title."""
        return self.source

    async def async_select_source(self, source: str) -> None:
        """Show a source on this zone."""
        if source not in self._source_ids:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_source",
                translation_placeholders={"source": source},
            )
        port = self._source_ids[source]
        try:
            await self.coordinator.client.async_set_route(self._zone, port)
        except MatrixError as err:
            raise HomeAssistantError(f"Could not switch the matrix: {err}") from err
        self.coordinator.async_set_updated_data(
            {**self.coordinator.data, self._zone: port}
        )
