"""Sensors for DSE GenComm."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DseConfigEntry, control_allowed, manual_keys
from .coordinator import DseCoordinator
from .entity import DseEntity, enable_manual
from .gencomm import AUX_CATEGORIES, AUX_SENDER_COUNT, MODE_SENSOR_KEY, SENSORS, SensorDef


async def async_setup_entry(
    hass: HomeAssistant, entry: DseConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Create sensors for every register the controller actually implements."""
    coordinator = entry.runtime_data
    data = coordinator.data
    # With control enabled the "Operating mode" select already shows the mode.
    manual = manual_keys(entry)
    implemented = data.get("implemented", set())
    skip = {MODE_SENSOR_KEY} if control_allowed(entry) else set()
    entities: list[SensorEntity] = [
        DseSensor(coordinator, sensor)
        for sensor in SENSORS
        if sensor.key not in skip
        and (sensor.key in implemented or sensor.key in manual)
    ]
    for i in range(1, AUX_SENDER_COUNT + 1):
        listed = (
            data.get(f"aux_sender_{i}_category") in AUX_CATEGORIES
            and f"aux_sender_{i}" in implemented
        )
        if listed or f"aux_sender_{i}" in manual:
            entities.append(DseAuxSender(coordinator, i))
    entities.append(DseActiveAlarms(coordinator))
    enable_manual(entities, manual)
    async_add_entities(entities)


class DseSensor(DseEntity, SensorEntity):
    """A numeric or enum register."""

    def __init__(self, coordinator: DseCoordinator, sensor: SensorDef) -> None:
        super().__init__(coordinator, sensor.key)
        self._sensor = sensor
        self._attr_name = sensor.name
        self._attr_native_unit_of_measurement = sensor.unit
        self._attr_suggested_display_precision = sensor.precision
        self._attr_entity_registry_enabled_default = sensor.enabled
        if sensor.diagnostic:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC
        if sensor.device_class:
            self._attr_device_class = SensorDeviceClass(sensor.device_class)
        if sensor.state_class:
            self._attr_state_class = SensorStateClass(sensor.state_class)
        if sensor.options:
            self._attr_options = sorted(set(sensor.options.values()))
            self._attr_translation_key = sensor.key

    @property
    def native_value(self) -> Any:
        value = self.coordinator.data.get(self._key)
        if value is not None and self._sensor.options:
            return self._sensor.options.get(int(value))
        return value


class DseAuxSender(DseEntity, SensorEntity):
    """Auxiliary sender whose unit depends on its configured category."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_registry_enabled_default = False

    def __init__(self, coordinator: DseCoordinator, index: int) -> None:
        super().__init__(coordinator, f"aux_sender_{index}")
        self._attr_name = f"Auxiliary sender {index}"
        self._category_key = f"aux_sender_{index}_category"

    @property
    def native_unit_of_measurement(self) -> str | None:
        category = self.coordinator.data.get(self._category_key)
        return AUX_CATEGORIES.get(category, (None, None))[0]

    @property
    def device_class(self) -> SensorDeviceClass | None:
        category = self.coordinator.data.get(self._category_key)
        dc = AUX_CATEGORIES.get(category, (None, None))[1]
        return SensorDeviceClass(dc) if dc else None

    @property
    def native_value(self) -> Any:
        return self.coordinator.data.get(self._key)


class DseActiveAlarms(DseEntity, SensorEntity):
    """Number of active alarms, with their names as an attribute."""

    _attr_name = "Active alarms"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:alert-circle-outline"

    def __init__(self, coordinator: DseCoordinator) -> None:
        super().__init__(coordinator, "active_alarm_count")

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.get("active_alarm_count")

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"alarms": self.coordinator.data.get("active_alarms", [])}
