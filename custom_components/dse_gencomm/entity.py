"""Base entity."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import DseCoordinator


class DseEntity(CoordinatorEntity[DseCoordinator]):
    """Common behaviour for all DSE entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: DseCoordinator, key: str) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._key = key
        self._attr_unique_id = f"{entry.unique_id or entry.entry_id}_{key}"
        data = coordinator.data or {}
        model = data.get("model_number")
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
            manufacturer=MANUFACTURER,
            model=f"GenComm controller (model code {model})" if model is not None else "GenComm controller",
            name=coordinator.identity or entry.title,
            serial_number=str(data["serial_number"]) if data.get("serial_number") is not None else None,
        )

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.data.get(self._key) is not None


def enable_manual(entities: list, manual: set[str]) -> None:
    """Entities the user explicitly asked for are enabled even if disabled by default."""
    for entity in entities:
        if getattr(entity, "_manual_key", entity._key) in manual:
            entity._attr_entity_registry_enabled_default = True
