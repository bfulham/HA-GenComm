"""Thin async Modbus client for DSE controllers (TCP or serial RTU)."""

from __future__ import annotations

import asyncio
import inspect
import logging
from typing import Any

from .const import (
    CONF_BAUDRATE,
    CONF_BYTESIZE,
    CONF_CONNECTION,
    CONF_PARITY,
    CONF_SLAVE,
    CONF_STOPBITS,
    CONNECTION_SERIAL,
    DEFAULT_TIMEOUT,
)

_LOGGER = logging.getLogger(__name__)

# DSE modules accept at most 125 registers per function 3 request.
MAX_READ = 125


class DseError(Exception):
    """Base error."""


class DseConnectionError(DseError):
    """Could not talk to the controller (timeout, link down, ...)."""


class DseExceptionResponse(DseError):
    """Controller answered with a Modbus exception (e.g. illegal address)."""

    def __init__(self, code: int | None) -> None:
        super().__init__(f"Modbus exception {code}")
        self.code = code


class DseClient:
    """Wraps pymodbus so the rest of the integration is version independent."""

    def __init__(self, config: dict[str, Any]) -> None:
        self._config = config
        self._slave: int = config[CONF_SLAVE]
        self._client: Any = None
        self._unit_kw = "device_id"
        self._lock = asyncio.Lock()

    # ----------------------------------------------------------------- setup
    def _create(self) -> Any:
        # Imported lazily so config flow import errors are reported cleanly.
        from pymodbus.client import AsyncModbusSerialClient, AsyncModbusTcpClient

        cfg = self._config
        if cfg[CONF_CONNECTION] == CONNECTION_SERIAL:
            client = AsyncModbusSerialClient(
                cfg["port"],
                baudrate=cfg[CONF_BAUDRATE],
                bytesize=cfg[CONF_BYTESIZE],
                parity=cfg[CONF_PARITY],
                stopbits=cfg[CONF_STOPBITS],
                timeout=DEFAULT_TIMEOUT,
            )
        else:
            client = AsyncModbusTcpClient(
                cfg["host"], port=cfg["port"], timeout=DEFAULT_TIMEOUT
            )
        # pymodbus renamed ``slave`` to ``device_id`` in 3.10
        params = inspect.signature(client.read_holding_registers).parameters
        self._unit_kw = "device_id" if "device_id" in params else "slave"
        return client

    async def connect(self) -> None:
        if self._client is None:
            self._client = self._create()
        if self._client.connected:
            return
        try:
            await self._client.connect()
        except Exception as err:  # noqa: BLE001
            raise DseConnectionError(str(err)) from err
        if not self._client.connected:
            raise DseConnectionError("Unable to connect")

    async def close(self) -> None:
        client, self._client = self._client, None
        if client is None:
            return
        try:
            result = client.close()
            if inspect.isawaitable(result):
                await result
        except Exception:  # noqa: BLE001
            _LOGGER.debug("Error closing Modbus client", exc_info=True)

    # ------------------------------------------------------------------- I/O
    async def read(self, address: int, count: int) -> list[int]:
        """Read holding registers (function 3)."""
        if count > MAX_READ:
            raise ValueError("too many registers")
        async with self._lock:
            await self.connect()
            try:
                rr = await self._client.read_holding_registers(
                    address, count=count, **{self._unit_kw: self._slave}
                )
            except Exception as err:  # noqa: BLE001
                await self.close()
                raise DseConnectionError(str(err)) from err
        if rr.isError():
            code = getattr(rr, "exception_code", None)
            if code is None:
                await self.close()
                raise DseConnectionError(str(rr))
            raise DseExceptionResponse(code)
        return list(rr.registers)

    async def write(self, address: int, values: list[int]) -> None:
        """Write holding registers (function 16), all in one request."""
        async with self._lock:
            await self.connect()
            try:
                rr = await self._client.write_registers(
                    address, values, **{self._unit_kw: self._slave}
                )
            except Exception as err:  # noqa: BLE001
                await self.close()
                raise DseConnectionError(str(err)) from err
        if rr.isError():
            code = getattr(rr, "exception_code", None)
            if code is None:
                raise DseConnectionError(str(rr))
            raise DseExceptionResponse(code)
