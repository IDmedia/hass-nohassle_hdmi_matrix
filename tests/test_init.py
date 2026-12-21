"""Tests for the HDMI matrix integration."""

from __future__ import annotations

from homeassistant.components.media_player import (
    ATTR_INPUT_SOURCE,
    DOMAIN as MP_DOMAIN,
    SERVICE_SELECT_SOURCE,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import ATTR_ENTITY_ID, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component

from custom_components.nohassle_hdmi_matrix.const import DOMAIN

YAML = {
    MP_DOMAIN: {
        "platform": DOMAIN,
        "host": "10.0.0.168",
        "zones": {1: {"name": "Main TV Source"}, 2: {"name": "Second TV Source"}},
        "sources": {1: {"name": "PC A"}, 2: {"name": "PC B"}, 3: {"name": "Xbox"}},
    }
}


async def test_yaml_import_keeps_entity_ids(hass: HomeAssistant, matrix) -> None:
    """The zones keep their entity ids, and the old service still works."""
    assert await async_setup_component(hass, MP_DOMAIN, YAML)
    await hass.async_block_till_done()

    main = hass.states.get("media_player.main_tv_source")
    assert main.attributes[ATTR_INPUT_SOURCE] == "PC A"
    assert main.attributes["source_list"] == ["PC A", "PC B", "Xbox"]
    assert (
        hass.states.get("media_player.second_tv_source").attributes[ATTR_INPUT_SOURCE]
        == "PC B"
    )

    await hass.services.async_call(
        MP_DOMAIN,
        "hdmi_matrix_set_zone",
        {ATTR_ENTITY_ID: "media_player.main_tv_source", "source": "Xbox"},
        blocking=True,
    )
    assert matrix.routes[0] == 2
    assert (
        hass.states.get("media_player.main_tv_source").attributes[ATTR_INPUT_SOURCE]
        == "Xbox"
    )


async def test_user_flow_and_options(hass: HomeAssistant, matrix) -> None:
    """A matrix is added in the UI; zones can be removed in the options."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"host": "10.0.0.168"}
    )
    assert result["step_id"] == "names"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"zone_1": "Living room"}
    )
    assert result["errors"] == {"base": "names_required"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "zone_1": "Living room",
            "zone_3": "Bedroom",
            "source_1": "PC",
            "source_3": "Kodi",
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    await hass.async_block_till_done()

    await hass.services.async_call(
        MP_DOMAIN,
        SERVICE_SELECT_SOURCE,
        {ATTR_ENTITY_ID: "media_player.bedroom", ATTR_INPUT_SOURCE: "PC"},
        blocking=True,
    )
    assert matrix.routes[2] == 0

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"zone_1": "Living room", "source_1": "PC"}
    )
    await hass.async_block_till_done()
    assert hass.states.get("media_player.bedroom") is None
    assert er.async_get(hass).async_get("media_player.bedroom") is None

    matrix.online = False
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("media_player.living_room").state == STATE_UNAVAILABLE
