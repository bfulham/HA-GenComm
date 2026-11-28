"""Control buttons (system control keys)."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DseConfigEntry, control_allowed
from .coordinator import DseCoordinator
from .entity import DseEntity
from .gencomm import (
    FN_CANCEL_TELEMETRY_START,
    FN_CLEAR_TELEMETRY_ALARM,
    FN_LAMP_TEST,
    FN_MUTE_ALARM,
    FN_RESET_ALARMS,
    FN_RESET_MAINS_FAILURE,
    FN_RESET_MAINTENANCE_1,
    FN_RESET_MAINTENANCE_2,
    FN_RESET_MAINTENANCE_3,
    FN_START_ENGINE,
    FN_TELEMETRY_START,
    FN_TRANSFER_TO_GENERATOR,
    FN_TRANSFER_TO_MAINS,
)


@dataclass(frozen=True, kw_only=True)
class DseButtonDescription(ButtonEntityDescription):
    function: int
    enabled_default: bool = True


BUTTONS: tuple[DseButtonDescription, ...] = (
    DseButtonDescription(key="start_engine", name="Start engine", function=FN_START_ENGINE, icon="mdi:engine"),
    DseButtonDescription(key="telemetry_start", name="Telemetry start", function=FN_TELEMETRY_START, icon="mdi:play-circle"),
    DseButtonDescription(key="cancel_telemetry_start", name="Cancel telemetry start", function=FN_CANCEL_TELEMETRY_START, icon="mdi:stop-circle"),
    DseButtonDescription(key="mute_alarm", name="Mute alarm", function=FN_MUTE_ALARM, icon="mdi:volume-off"),
    DseButtonDescription(key="reset_alarms", name="Reset alarms", function=FN_RESET_ALARMS, icon="mdi:alert-remove"),
    DseButtonDescription(key="transfer_to_generator", name="Transfer to generator", function=FN_TRANSFER_TO_GENERATOR, icon="mdi:transfer-right"),
    DseButtonDescription(key="transfer_to_mains", name="Transfer to mains", function=FN_TRANSFER_TO_MAINS, icon="mdi:transfer-left"),
    DseButtonDescription(key="reset_mains_failure", name="Reset mains failure", function=FN_RESET_MAINS_FAILURE, enabled_default=False),
    DseButtonDescription(key="lamp_test", name="Lamp test", function=FN_LAMP_TEST, icon="mdi:lightbulb-on", entity_category=EntityCategory.DIAGNOSTIC),
    DseButtonDescription(key="clear_telemetry_alarm", name="Clear telemetry alarm flag", function=FN_CLEAR_TELEMETRY_ALARM, enabled_default=False),
    DseButtonDescription(key="reset_maintenance_1", name="Reset maintenance alarm 1", function=FN_RESET_MAINTENANCE_1, enabled_default=False),
    DseButtonDescription(key="reset_maintenance_2", name="Reset maintenance alarm 2", function=FN_RESET_MAINTENANCE_2, enabled_default=False),
    DseButtonDescription(key="reset_maintenance_3", name="Reset maintenance alarm 3", function=FN_RESET_MAINTENANCE_3, enabled_default=False),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: DseConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    if control_allowed(entry):
        async_add_entities(DseButton(entry.runtime_data, d) for d in BUTTONS)


class DseButton(DseEntity, ButtonEntity):
    """Sends one system control key to the controller."""

    entity_description: DseButtonDescription

    def __init__(self, coordinator: DseCoordinator, description: DseButtonDescription) -> None:
        super().__init__(coordinator, f"button_{description.key}")
        self.entity_description = description
        self._attr_entity_registry_enabled_default = description.enabled_default

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    async def async_press(self) -> None:
        await self.coordinator.async_send_control(self.entity_description.function)
