"""Deep Sea Electronics (DSE) GenComm integration."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import homeassistant.helpers.config_validation as cv
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.typing import ConfigType

from .const import CONF_ALLOW_CONTROL, CONF_MANUAL_CREATE, CONF_MANUAL_ENTITIES, DOMAIN
from .coordinator import DseCoordinator

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.SELECT,
    Platform.BUTTON,
    Platform.SWITCH,
]

type DseConfigEntry = ConfigEntry[DseCoordinator]

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

CARD_FILE = Path(__file__).parent / "frontend" / "dse-controller-card.js"
CARD_URL = f"/{DOMAIN}/dse-controller-card.js"


def _read_version() -> str:
    return json.loads((Path(__file__).parent / "manifest.json").read_text())["version"]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve and auto-load the controller mimic card."""
    try:
        from homeassistant.components.frontend import add_extra_js_url
        from homeassistant.components.http import StaticPathConfig

        if not CARD_FILE.is_file():
            _LOGGER.error("Mimic card file missing: %s", CARD_FILE)
            return True
        version = await hass.async_add_executor_job(_read_version)
        await hass.http.async_register_static_paths(
            [StaticPathConfig(CARD_URL, str(CARD_FILE), cache_headers=False)]
        )
        add_extra_js_url(hass, f"{CARD_URL}?v={version}")
        _LOGGER.debug("Mimic card registered at %s", CARD_URL)
    except Exception:  # the card is optional, never block the integration
        _LOGGER.exception("Could not register the DSE mimic card")
    return True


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
