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
    CONF_MANUAL_CREATE,
    CONF_MANUAL_ENTITIES,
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
from .gencomm import address, decode_value, missing_items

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


_SLAVE = {
    vol.Required(CONF_SLAVE, default=DEFAULT_SLAVE): vol.All(
        vol.Coerce(int), vol.Range(min=1, max=247)
    ),
}

TCP_CONN_SCHEMA = vol.Schema(
    {
        vol.Required("host"): str,
        vol.Required("port", default=DEFAULT_PORT): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=65535)
        ),
        **_SLAVE,
    }
)

SERIAL_CONN_SCHEMA = vol.Schema(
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
        **_SLAVE,
    }
)


def _unique_id(config: dict[str, Any], info: dict[str, Any]) -> str:
    if info["serial"] is not None:
        return f"{info['manufacturer']}-{info['model']}-{info['serial']}"
    return f"{config.get('host') or config['port']}-{config[CONF_SLAVE]}"


def _entity_options(
    entry: ConfigEntry, control: bool, selected: set[str]
) -> list[selector.SelectOptionDict]:
    """Entities the controller gave no value for (plus those already chosen)."""
    coordinator = getattr(entry, "runtime_data", None)
    data = coordinator.data if coordinator is not None and coordinator.data else {}
    items = missing_items(data, selected, control)
    items.sort(key=lambda i: (i.group, i.name))
    return [
        selector.SelectOptionDict(value=i.key, label=f"{i.group}: {i.name}")
        for i in items
    ]


class _SettingsSteps:
    """Settings + "manually create entities" steps shared by reconfigure and options."""

    _settings: dict[str, Any]

    def _entry(self) -> ConfigEntry:
        raise NotImplementedError

    async def _async_finish(self, settings: dict[str, Any]) -> ConfigFlowResult:
        raise NotImplementedError

    async def async_step_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._entry()
        current = {**entry.data, **entry.options}
        if user_input is not None:
            self._settings = dict(user_input)
            if user_input[CONF_MANUAL_CREATE]:
                return await self.async_step_entities()
            return await self._async_finish(self._settings)

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=current.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): _DELAY_SELECTOR,
                vol.Required(
                    CONF_ALLOW_CONTROL, default=current.get(CONF_ALLOW_CONTROL, False)
                ): bool,
                vol.Required(
                    CONF_MANUAL_CREATE, default=current.get(CONF_MANUAL_CREATE, False)
                ): bool,
            }
        )
        return self.async_show_form(step_id="settings", data_schema=schema)

    async def async_step_entities(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._entry()
        current = {**entry.data, **entry.options}
        if user_input is not None:
            self._settings[CONF_MANUAL_ENTITIES] = list(
                user_input.get(CONF_MANUAL_ENTITIES, [])
            )
            return await self._async_finish(self._settings)

        selected = set(current.get(CONF_MANUAL_ENTITIES, []))
        options = _entity_options(entry, self._settings[CONF_ALLOW_CONTROL], selected)
        valid = {o["value"] for o in options}
        if options:
            schema = vol.Schema(
                {
                    vol.Optional(
                        CONF_MANUAL_ENTITIES,
                        default=[k for k in current.get(CONF_MANUAL_ENTITIES, []) if k in valid],
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=options,
                            multiple=True,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                }
            )
        else:
            schema = vol.Schema({})
        return self.async_show_form(
            step_id="entities",
            data_schema=schema,
            description_placeholders={"count": str(len(options))},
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


class DseConfigFlow(_SettingsSteps, ConfigFlow, domain=DOMAIN):
    """Handle a config flow."""

    VERSION = 1
    _reconfigure_data: dict[str, Any]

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
                await self.async_set_unique_id(_unique_id(config, info))
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"DSE controller ({target})", data=config
                )

        return self.async_show_form(
            step_id=kind,
            data_schema=self.add_suggested_values_to_schema(schema, user_input),
            errors=errors,
        )

    # ------------------------------------------------------------ reconfigure
    def _entry(self) -> ConfigEntry:
        return self._get_reconfigure_entry()

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Edit connection, update delay, control and manually created entities."""
        entry = self._get_reconfigure_entry()
        kind = entry.data[CONF_CONNECTION]
        schema = TCP_CONN_SCHEMA if kind == CONNECTION_TCP else SERIAL_CONN_SCHEMA
        errors: dict[str, str] = {}
        if user_input is not None:
            config = {**entry.data, **user_input}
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
                if (
                    info["serial"] is not None
                    and entry.unique_id
                    and _unique_id(config, info) != entry.unique_id
                ):
                    return self.async_abort(reason="wrong_device")
                self._reconfigure_data = config
                return await self.async_step_settings()

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                schema, user_input or dict(entry.data)
            ),
            errors=errors,
        )

    async def _async_finish(self, settings: dict[str, Any]) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        # Changing data/options reloads the entry through its update listener.
        self.hass.config_entries.async_update_entry(
            entry,
            data=self._reconfigure_data,
            options={**entry.options, **settings},
        )
        return self.async_abort(reason="reconfigure_successful")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return DseOptionsFlow()


class DseOptionsFlow(_SettingsSteps, OptionsFlow):
    """Options: update delay, control entities, manually created entities."""

    def _entry(self) -> ConfigEntry:
        return self.config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self.async_step_settings()

    async def _async_finish(self, settings: dict[str, Any]) -> ConfigFlowResult:
        return self.async_create_entry(data={**self.config_entry.options, **settings})
