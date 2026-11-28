"""Data update coordinator for DSE GenComm."""

from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .client import DseClient, DseConnectionError, DseExceptionResponse
from .const import CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL, DOMAIN
from .gencomm import (
    BLOCKS,
    CONTROL_KEY_ADDRESS,
    IDENTITY_ADDRESS,
    IDENTITY_LENGTH,
    REMOTE_CONTROL_ADDRESS,
    control_payload,
    decode_all,
    decode_string,
)

_LOGGER = logging.getLogger(__name__)


class DseCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Polls the controller and sends control commands."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        interval = entry.options.get(
            CONF_SCAN_INTERVAL, entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(seconds=interval),
        )
        self.client = DseClient(dict(entry.data))
        self._unsupported: set[str] = set()
        self._discovered = False
        self.identity: str | None = None

    async def async_shutdown(self) -> None:
        await super().async_shutdown()
        await self.client.close()

    async def async_read_identity(self) -> None:
        """Read the user defined identity string (page 24), best effort."""
        try:
            values = await self.client.read(IDENTITY_ADDRESS, IDENTITY_LENGTH)
        except (DseConnectionError, DseExceptionResponse):
            return
        self.identity = decode_string(values) or None

    async def _async_update_data(self) -> dict[str, Any]:
        regs: dict[int, int] = {}
        for block in BLOCKS:
            if block.name in self._unsupported:
                continue
            try:
                values = await self.client.read(block.address, block.count)
            except DseExceptionResponse as err:
                if not self._discovered:
                    _LOGGER.debug(
                        "Block %s not supported by this controller (%s)", block.name, err
                    )
                    self._unsupported.add(block.name)
                continue
            except DseConnectionError as err:
                raise UpdateFailed(f"Communication error: {err}") from err
            for i, value in enumerate(values):
                regs[block.address + i] = value

        self._discovered = True
        if not regs:
            raise UpdateFailed("Controller did not return any supported register")
        return decode_all(regs)

    # -------------------------------------------------------------- commands
    async def async_send_control(self, function: int) -> None:
        """Send a system control key (key + complement in one write)."""
        await self._write(CONTROL_KEY_ADDRESS, control_payload(function))

    async def async_set_remote_control(self, number: int, on: bool) -> None:
        """Set remote control source ``number`` (1 based)."""
        await self._write(REMOTE_CONTROL_ADDRESS + number - 1, [1 if on else 0])

    async def _write(self, address: int, values: list[int]) -> None:
        try:
            await self.client.write(address, values)
        except DseExceptionResponse as err:
            raise HomeAssistantError(
                f"The controller rejected the command ({err}); it may be unsupported "
                "by this module, or locked by its configuration"
            ) from err
        except DseConnectionError as err:
            raise HomeAssistantError(f"Communication error: {err}") from err
        await self.async_request_refresh()
