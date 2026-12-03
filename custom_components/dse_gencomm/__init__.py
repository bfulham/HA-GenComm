"""Deep Sea Electronics (DSE) GenComm integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import CONF_ALLOW_CONTROL, CONF_MANUAL_CREATE, CONF_MANUAL_ENTITIES
from .coordinator import DseCoordinator

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.SELECT,
    Platform.BUTTON,
    Platform.SWITCH,
]

type DseConfigEntry = ConfigEntry[DseCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: DseConfigEntry) -> bool:
    """Set up a DSE controller from a config entry."""
    coordinator = DseCoordinator(hass, entry)
    await coordinator.async_read_identity()
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: DseConfigEntry) -> bool:
    """Unload a config entry."""
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        await entry.runtime_data.async_shutdown()
    return unloaded


async def _async_reload(hass: HomeAssistant, entry: DseConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


def control_allowed(entry: ConfigEntry) -> bool:
    """Whether the user enabled write/control entities."""
    return bool(entry.options.get(CONF_ALLOW_CONTROL, entry.data.get(CONF_ALLOW_CONTROL, False)))


def manual_keys(entry: ConfigEntry) -> set[str]:
    """Entity keys the user chose to create even though the controller gave no value."""
    opts = {**entry.data, **entry.options}
    if not opts.get(CONF_MANUAL_CREATE):
        return set()
    return set(opts.get(CONF_MANUAL_ENTITIES, []))
