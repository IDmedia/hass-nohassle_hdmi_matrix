"""The No Hassle AV HDMI Matrix integration."""

from __future__ import annotations

from homeassistant.components.media_player import DOMAIN as MP_DOMAIN
from homeassistant.const import ATTR_ENTITY_ID, CONF_HOST, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    entity_registry as er,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType
import voluptuous as vol

from .api import MatrixClient, MatrixError
from .const import (
    ATTR_SOURCE,
    CONF_ZONES,
    DOMAIN,
    MANUFACTURER,
    MODEL,
    SERVICE_SET_ZONE,
)
from .coordinator import MatrixConfigEntry, MatrixCoordinator

PLATFORMS = [Platform.MEDIA_PLAYER]

CONFIG_SCHEMA = cv.platform_only_config_schema(DOMAIN)

SET_ZONE_SCHEMA = vol.Schema(
    {
        vol.Optional(ATTR_ENTITY_ID): cv.comp_entity_ids,
        vol.Required(ATTR_SOURCE): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the service of the YAML version, media_player.hdmi_matrix_set_zone."""

    async def _set_zone(call: ServiceCall) -> None:
        # Same as media_player.select_source, which is the preferred way.
        entity_ids = call.data.get(ATTR_ENTITY_ID)
        for entry in hass.config_entries.async_loaded_entries(DOMAIN):
            for entity in entry.runtime_data.zone_entities:
                if not entity_ids or entity.entity_id in entity_ids:
                    await entity.async_select_source(call.data[ATTR_SOURCE])

    hass.services.async_register(
        MP_DOMAIN, SERVICE_SET_ZONE, _set_zone, schema=SET_ZONE_SCHEMA
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: MatrixConfigEntry) -> bool:
    """Set up a matrix from a config entry."""
    client = MatrixClient(async_get_clientsession(hass), entry.data[CONF_HOST])
    try:
        await client.async_detect()
    except MatrixError as err:
        raise ConfigEntryNotReady(str(err)) from err

    coordinator = MatrixCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    _async_setup_devices(hass, entry, client.host)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


def _async_setup_devices(
    hass: HomeAssistant, entry: MatrixConfigEntry, host: str
) -> None:
    """Create the matrix device and tidy up the registry.

    All zones are entities of the one matrix device. Version 2.0.0 made a
    device per zone; their entities are moved to the matrix device before
    those devices are removed (removing a device also removes its entities).
    Entities of zones taken out in the options are removed.
    """
    device_registry = dr.async_get(hass)
    matrix = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, entry.entry_id)},
        manufacturer=MANUFACTURER,
        model=MODEL,
        name=entry.title,
        configuration_url=f"http://{host}",
    )

    zones = {f"{entry.entry_id}_zone_{zone}" for zone in entry.options[CONF_ZONES]}
    entity_registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(entity_registry, entry.entry_id):
        if entity.unique_id not in zones:
            entity_registry.async_remove(entity.entity_id)
        elif entity.device_id != matrix.id:
            entity_registry.async_update_entity(entity.entity_id, device_id=matrix.id)

    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        if device.id != matrix.id:
            device_registry.async_update_device(
                device.id, remove_config_entry_id=entry.entry_id
            )


async def async_unload_entry(hass: HomeAssistant, entry: MatrixConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_update_listener(hass: HomeAssistant, entry: MatrixConfigEntry) -> None:
    """Reload when the options change."""
    await hass.config_entries.async_reload(entry.entry_id)
