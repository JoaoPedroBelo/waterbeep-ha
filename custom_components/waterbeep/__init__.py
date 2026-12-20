"""The Waterbeep (EPAL) integration.

Author: João Belo
Independent open-source integration for the Aquamatrix Waterbeep water
telemetry service. Not affiliated with Aquamatrix or EPAL.
"""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady

from .api import WaterbeepUnavailableError, mask_user_code
from .const import CONF_USERNAME, DOMAIN
from .coordinator import WaterbeepCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Waterbeep from a config entry."""
    _LOGGER.debug("Setting up Waterbeep integration")

    # Home Assistant writes the entry title to its own log when setup fails, and
    # entries created before 0.4.4 carry the full User Code (a NIF) in it. Mask it
    # before anything can fail; a title the user chose is left alone.
    user_code = entry.data[CONF_USERNAME]
    if entry.title == f"Waterbeep ({user_code})":
        hass.config_entries.async_update_entry(
            entry, title=f"Waterbeep ({mask_user_code(user_code)})"
        )

    # Options override data for configurable fields.
    config = {**entry.data, **entry.options}

    coordinator = WaterbeepCoordinator(hass, config)

    # Fail fast (ConfigEntryNotReady triggers HA retry) if the first poll fails.
    # Except when the site is up but serving something else (maintenance, an error
    # page): that can last days and HA would retry every 80 seconds, so set up with
    # unavailable entities and leave it to the twice-daily schedule.
    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryNotReady:
        failure = coordinator.last_exception
        if failure is None or not isinstance(
            failure.__cause__, WaterbeepUnavailableError
        ):
            raise
        _LOGGER.warning(
            "Waterbeep is not available, trying again at the next scheduled poll: %s",
            failure,
        )
        coordinator.data = {}

    hass.data.setdefault(DOMAIN, {})
    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Poll twice a day (01:00 / 13:00) instead of a periodic interval.
    coordinator.async_setup_schedule()
    entry.async_on_unload(coordinator.async_teardown_schedule)

    # Options (the automatic-2FA settings) are read at setup, so apply edits by
    # reloading the entry.
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    _LOGGER.info("Waterbeep integration setup complete")
    return True


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload the entry after its options change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    _LOGGER.debug("Unloading Waterbeep integration")

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        coordinator: WaterbeepCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.client.close()

    return unload_ok
