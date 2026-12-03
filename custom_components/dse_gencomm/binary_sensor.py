"""Binary sensors: status flags, named alarms and virtual outputs."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DseConfigEntry, control_allowed, manual_keys
from .coordinator import DseCoordinator
from .entity import DseEntity, enable_manual
from .gencomm import (
    ALARM_ACTIVE_CODES,
    ALARM_CONDITIONS,
    ALARM_NAMES,
    FLAG_TELEMETRY_START,
    FLAG_USER_CONTROLS_LOCKED,
    FLAGS,
    VIRTUAL_OUTPUT_COUNT,
    FlagDef,
)


async def async_setup_entry(
    hass: HomeAssistant, entry: DseConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator = entry.runtime_data
    data = coordinator.data
    manual = manual_keys(entry)
    implemented = data.get("implemented", set())
    flags = list(FLAGS)
    if not control_allowed(entry):
        # With control enabled these two are switches instead.
        flags += [FLAG_USER_CONTROLS_LOCKED, FLAG_TELEMETRY_START]
    entities: list[BinarySensorEntity] = [
        DseRunning(coordinator),
        *(
            DseFlag(coordinator, flag)
            for flag in flags
            if flag.key in implemented or flag.key in manual
        ),
    ]
    for index, name in enumerate(ALARM_NAMES):
        cond = data.get(f"alarm_{index}")
        if f"alarm_{index}" in implemented or f"alarm_{index}" in manual:
            # Alarms configured as "disabled" (condition 0) start disabled.
            entities.append(DseAlarm(coordinator, index, name, enabled=cond != 0))
    for n in range(1, VIRTUAL_OUTPUT_COUNT + 1):
        if f"virtual_output_{n}" in implemented or f"virtual_output_{n}" in manual:
            entities.append(DseVirtualOutput(coordinator, n))
    enable_manual(entities, manual)
    async_add_entities(entities)


class DseRunning(DseEntity, BinarySensorEntity):
    """Engine running, derived from engine speed (or generator frequency)."""

    _attr_name = "Engine running"
    _attr_device_class = BinarySensorDeviceClass.RUNNING

    def __init__(self, coordinator: DseCoordinator) -> None:
        super().__init__(coordinator, "engine_running")

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.get(self._key)


class DseFlag(DseEntity, BinarySensorEntity):
    """A status bit from page 3."""

    def __init__(self, coordinator: DseCoordinator, flag: FlagDef) -> None:
        super().__init__(coordinator, flag.key)
        self._attr_name = flag.name
        self._attr_entity_registry_enabled_default = flag.enabled
        if flag.device_class:
            self._attr_device_class = BinarySensorDeviceClass(flag.device_class)
        if flag.diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.get(self._key)


class DseAlarm(DseEntity, BinarySensorEntity):
    """A named alarm from page 154."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(
        self, coordinator: DseCoordinator, index: int, name: str, enabled: bool
    ) -> None:
        super().__init__(coordinator, f"alarm_{index}")
        self._attr_name = name
        self._attr_entity_registry_enabled_default = enabled

    @property
    def is_on(self) -> bool | None:
        cond = self.coordinator.data.get(self._key)
        return None if cond is None else cond in ALARM_ACTIVE_CODES

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        cond = self.coordinator.data.get(self._key)
        return {
            "condition": ALARM_CONDITIONS.get(cond, f"unknown_{cond}"),
            "condition_code": cond,
        }


class DseVirtualOutput(DseEntity, BinarySensorEntity):
    """Virtual output / LED (page 191), e.g. 'generator available'.

    Which function each one performs is set in the controller configuration
    (DSE Configuration Suite), so they are disabled by default; rename the
    ones you use.
    """

    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: DseCoordinator, number: int) -> None:
        super().__init__(coordinator, f"virtual_output_{number}")
        self._attr_name = f"Virtual output {number}"

    @property
    def is_on(self) -> bool | None:
        return self.coordinator.data.get(self._key)
