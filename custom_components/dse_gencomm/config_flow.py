"""Config flow for DSE GenComm."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector

from .client import DseClient, DseConnectionError, DseError
from .const import (
    CONF_ALLOW_CONTROL,
    CONF_BAUDRATE,
    CONF_BYTESIZE,
    CONF_CONNECTION,
    CONF_PARITY,
    CONF_SCAN_INTERVAL,
    CONF_SLAVE,
    CONF_STOPBITS,
    CONNECTION_SERIAL,
    CONNECTION_TCP,
    DEFAULT_BAUDRATE,
    DEFAULT_BYTESIZE,
    DEFAULT_PARITY,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLAVE,
    DEFAULT_STOPBITS,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .gencomm import address, decode_value

_LOGGER = logging.getLogger(__name__)

_DELAY_SELECTOR = selector.NumberSelector(
    selector.NumberSelectorConfig(
        min=MIN_SCAN_INTERVAL,
        max=MAX_SCAN_INTERVAL,
        step=0.05,
        mode=selector.NumberSelectorMode.BOX,
        unit_of_measurement="s",
    )
)

_COMMON = {
    vol.Required(CONF_SLAVE, default=DEFAULT_SLAVE): vol.All(
        vol.Coerce(int), vol.Range(min=1, max=247)
    ),
    vol.Required(CONF_SCAN_INTERVAL, default=DEFAULT_SCAN_INTERVAL): _DELAY_SELECTOR,
    vol.Required(CONF_ALLOW_CONTROL, default=False): bool,
}

TCP_SCHEMA = vol.Schema(
    {
        vol.Required("host"): str,
        vol.Required("port", default=DEFAULT_PORT): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=65535)
        ),
        **_COMMON,
    }
)

SERIAL_SCHEMA = vol.Schema(
    {
        vol.Required("port"): str,
        vol.Required(CONF_BAUDRATE, default=DEFAULT_BAUDRATE): vol.In(
            [1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200]
        ),
        vol.Required(CONF_BYTESIZE, default=DEFAULT_BYTESIZE): vol.In([7, 8]),
        vol.Required(CONF_PARITY, default=DEFAULT_PARITY): selector.SelectSelector(
            selector.SelectSelectorConfig(options=["N", "E", "O"])
        ),
        vol.Required(CONF_STOPBITS, default=DEFAULT_STOPBITS): vol.In([1, 2]),
        **_COMMON,
    }
)


async def _probe(config: dict[str, Any]) -> dict[str, Any]:
    """Connect and read the identity registers (page 3, offsets 0-3)."""
    client = DseClient(config)
    try:
        regs = await client.read(address(3, 0), 4)
    finally:
        await client.close()
    mapping = dict(enumerate(regs))
    return {
        "manufacturer": decode_value(mapping, 0),
        "model": decode_value(mapping, 1),
        "serial": decode_value(mapping, 2, size=2),
    }


class DseConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="user", menu_options=[CONNECTION_TCP, CONNECTION_SERIAL]
        )

    async def async_step_tcp(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._connect_step(CONNECTION_TCP, TCP_SCHEMA, user_input)

    async def async_step_serial(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._connect_step(CONNECTION_SERIAL, SERIAL_SCHEMA, user_input)

    async def _connect_step(
        self,
        kind: str,
        schema: vol.Schema,
        user_input: dict[str, Any] | None,
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            config = {CONF_CONNECTION: kind, **user_input}
            try:
                info = await _probe(config)
            except DseConnectionError:
                errors["base"] = "cannot_connect"
            except DseError:
                errors["base"] = "invalid_response"
            except Exception:  # noqa: BLE001
                _LOGGER.exception("Unexpected error probing controller")
                errors["base"] = "unknown"
            else:
                target = config.get("host") or config["port"]
                if info["serial"] is not None:
                    unique_id = f"{info['manufacturer']}-{info['model']}-{info['serial']}"
                else:
                    unique_id = f"{target}-{config[CONF_SLAVE]}"
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"DSE controller ({target})", data=config
                )

        return self.async_show_form(
            step_id=kind,
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return DseOptionsFlow()


class DseOptionsFlow(OptionsFlow):
    """Options: poll interval and whether control entities are created."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)

        entry = self.config_entry
        current = {**entry.data, **entry.options}
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=current.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): _DELAY_SELECTOR,
                vol.Required(
                    CONF_ALLOW_CONTROL, default=current.get(CONF_ALLOW_CONTROL, False)
                ): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
