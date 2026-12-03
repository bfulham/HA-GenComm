"""Switches: remote control outputs, user-control lock, telemetry start."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DseConfigEntry, control_allowed, manual_keys
from .coordinator import DseCoordinator
from .entity import DseEntity, enable_manual
from .gencomm import (
    FLAG_TELEMETRY_START,
    FLAG_USER_CONTROLS_LOCKED,
    FN_CANCEL_TELEMETRY_START,
    FN_LOCK_CONTROLS,
    FN_TELEMETRY_START,
    FN_UNLOCK_CONTROLS,
    REMOTE_CONTROL_COUNT,
)


async def async_setup_entry(
    hass: HomeAssistant, entry: DseConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    if not control_allowed(entry):
        return
    coordinator = entry.runtime_data
    data = coordinator.data
    manual = manual_keys(entry)
    implemented = data.get("implemented", set())
    entities: list[SwitchEntity] = []
    if FLAG_USER_CONTROLS_LOCKED.key in implemented or FLAG_USER_CONTROLS_LOCKED.key in manual:
        entities.append(
            DseKeySwitch(
                coordinator,
                FLAG_USER_CONTROLS_LOCKED.key,
                "Lock user controls",
                on_function=FN_LOCK_CONTROLS,
                off_function=FN_UNLOCK_CONTROLS,
                icon="mdi:lock",
            )
        )
    if FLAG_TELEMETRY_START.key in implemented or FLAG_TELEMETRY_START.key in manual:
        entities.append(
            DseKeySwitch(
                coordinator,
                FLAG_TELEMETRY_START.key,
                "Telemetry start in auto",
                on_function=FN_TELEMETRY_START,
                off_function=FN_CANCEL_TELEMETRY_START,
                icon="mdi:engine",
            )
        )
    for n in range(1, REMOTE_CONTROL_COUNT + 1):
        if f"remote_control_{n}" in implemented or f"remote_control_{n}" in manual:
            entities.append(DseRemoteControl(coordinator, n))
    enable_manual(entities, manual)
    async_add_entities(entities)


class DseKeySwitch(DseEntity, SwitchEntity):
    """Switch whose on/off are two system control keys."""

    def __init__(
        self,
        coordinator: DseCoordinator,
        key: str,
        name: str,
        *,
        on_function: int,
        off_function: int,
        icon: str | None = None,
    ) -> None:
        super().__init__(coordinator, f"switch_{key}")
        self._state_key = key
        self._manual_key = key
        self._attr_name = name
        self._attr_icon = icon
        self._on = on_function
        self._off = off_function

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.get(self._state_key)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_send_control(self._on)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_send_control(self._off)


class DseRemoteControl(DseEntity, SwitchEntity):
    """Remote control source 1-10 (page 193).

    Only has an effect if the controller's output / LED / PLC is configured to
    use the matching "Remote control N" source in DSE Configuration Suite.
    """

    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: DseCoordinator, number: int) -> None:
        super().__init__(coordinator, f"remote_control_{number}")
        self._number = number
        self._attr_name = f"Remote control {number}"

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.get(self._key)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_remote_control(self._number, True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_remote_control(self._number, False)
