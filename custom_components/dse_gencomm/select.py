"""Operating mode select."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DseConfigEntry, control_allowed, manual_keys
from .coordinator import DseCoordinator
from .entity import DseEntity, enable_manual
from .gencomm import CONTROL_MODES, MODE_FUNCTIONS


async def async_setup_entry(
    hass: HomeAssistant, entry: DseConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    manual = manual_keys(entry)
    if control_allowed(entry) and (
        "control_mode" in entry.runtime_data.data.get("implemented", set())
        or "control_mode" in manual
    ):
        entities = [DseModeSelect(entry.runtime_data)]
        enable_manual(entities, manual)
        async_add_entities(entities)


class DseModeSelect(DseEntity, SelectEntity):
    """Select the controller operating mode (stop / auto / manual / test / off)."""

    _attr_name = "Operating mode"
    _attr_translation_key = "operating_mode"
    _attr_options = list(MODE_FUNCTIONS)

    def __init__(self, coordinator: DseCoordinator) -> None:
        super().__init__(coordinator, "operating_mode")
        self._manual_key = "control_mode"

    @property
    def available(self) -> bool:
        return self.coordinator.last_update_success

    @property
    def current_option(self) -> str | None:
        code = self.coordinator.data.get("control_mode")
        mode = CONTROL_MODES.get(code) if code is not None else None
        # user_configuration / test_off_load are reported but cannot be selected
        return mode if mode in MODE_FUNCTIONS else None

    @property
    def extra_state_attributes(self) -> dict[str, str | None]:
        """Reported mode, including ones that cannot be selected remotely."""
        code = self.coordinator.data.get("control_mode")
        return {"reported_mode": CONTROL_MODES.get(code) if code is not None else None}

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_send_control(MODE_FUNCTIONS[option])
