"""Config flow for the No Hassle AV HDMI Matrix integration."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_HOST, CONF_NAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import voluptuous as vol

from .api import MatrixClient, MatrixError
from .const import CONF_SOURCES, CONF_ZONES, DOMAIN, MAX_PORTS

_LOGGER = logging.getLogger(__name__)


def _names_schema(zones: dict[str, str], sources: dict[str, str]) -> vol.Schema:
    """One optional name field per output (zone) and input (source)."""
    fields: dict[Any, Any] = {}
    for kind, names in (("zone", zones), ("source", sources)):
        for port in range(1, MAX_PORTS + 1):
            name = names.get(str(port))
            fields[
                vol.Optional(
                    f"{kind}_{port}",
                    description={"suggested_value": name} if name else None,
                )
            ] = str
    return vol.Schema(fields)


def _names_from_input(user_input: dict[str, Any]) -> dict[str, dict[str, str]]:
    result: dict[str, dict[str, str]] = {CONF_ZONES: {}, CONF_SOURCES: {}}
    for key, value in user_input.items():
        kind, _, port = key.partition("_")
        if value and value.strip():
            result[CONF_ZONES if kind == "zone" else CONF_SOURCES][port] = value.strip()
    return result


class HdmiMatrixConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for an HDMI matrix."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._host: str | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> HdmiMatrixOptionsFlow:
        """Return the options flow."""
        return HdmiMatrixOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address of the matrix."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            await self.async_set_unique_id(host)
            self._abort_if_unique_id_configured()
            client = MatrixClient(async_get_clientsession(self.hass), host)
            try:
                await client.async_detect()
            except MatrixError:
                errors["base"] = "cannot_connect"
            else:
                self._host = host
                return await self.async_step_names()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            errors=errors,
        )

    async def async_step_names(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Name the zones (outputs) and sources (inputs)."""
        errors: dict[str, str] = {}
        if user_input is not None:
            names = _names_from_input(user_input)
            if names[CONF_ZONES] and names[CONF_SOURCES]:
                return self.async_create_entry(
                    title=f"HDMI Matrix ({self._host})",
                    data={CONF_HOST: self._host},
                    options=names,
                )
            errors["base"] = "names_required"
        return self.async_show_form(
            step_id="names",
            data_schema=_names_schema({}, {}),
            errors=errors,
        )

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Import a matrix from configuration.yaml."""
        host = import_data[CONF_HOST]
        await self.async_set_unique_id(host)
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=f"HDMI Matrix ({host})",
            data={CONF_HOST: host},
            options={
                CONF_ZONES: {
                    str(zone): extra[CONF_NAME]
                    for zone, extra in import_data[CONF_ZONES].items()
                },
                CONF_SOURCES: {
                    str(source): extra[CONF_NAME]
                    for source, extra in import_data[CONF_SOURCES].items()
                },
            },
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address of the matrix."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                await MatrixClient(
                    async_get_clientsession(self.hass), host
                ).async_detect()
            except MatrixError:
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(
                    entry, unique_id=host, data_updates={CONF_HOST: host}
                )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=vol.Schema(
                {vol.Required(CONF_HOST, default=entry.data[CONF_HOST]): str}
            ),
            errors=errors,
        )


class HdmiMatrixOptionsFlow(OptionsFlow):
    """Rename, add or remove zones and sources."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit the names."""
        errors: dict[str, str] = {}
        if user_input is not None:
            names = _names_from_input(user_input)
            if names[CONF_ZONES] and names[CONF_SOURCES]:
                return self.async_create_entry(data=names)
            errors["base"] = "names_required"
        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=_names_schema(options[CONF_ZONES], options[CONF_SOURCES]),
            errors=errors,
        )
