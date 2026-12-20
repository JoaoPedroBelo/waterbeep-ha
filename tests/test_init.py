"""Tests for setting up a Waterbeep config entry."""

from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState, current_entry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.waterbeep import async_setup_entry
from custom_components.waterbeep.api import (
    WaterbeepConnectionError,
    WaterbeepUnavailableError,
    mask_user_code,
)
from custom_components.waterbeep.const import CONF_PASSWORD, CONF_USERNAME, DOMAIN

USER_INPUT = {CONF_USERNAME: "12345678", CONF_PASSWORD: "secret"}


def test_mask_user_code_keeps_only_the_last_three_digits() -> None:
    """The masked code never carries more than three digits."""
    assert mask_user_code("12345678") == "*****678"


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Waterbeep (12345678)", "Waterbeep (*****678)"),
        ("Casa", "Casa"),
    ],
)
async def test_setup_masks_the_user_code_in_an_old_title(
    hass: HomeAssistant, title: str, expected: str
) -> None:
    """The title is masked before the first poll, even when that poll fails."""
    entry = MockConfigEntry(
        domain=DOMAIN, data=USER_INPUT, unique_id="12345678", title=title
    )
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)

    with patch("custom_components.waterbeep.WaterbeepCoordinator") as mock_coordinator:
        mock_coordinator.return_value.async_config_entry_first_refresh = AsyncMock(
            side_effect=RuntimeError("poll failed")
        )
        with pytest.raises(RuntimeError):
            await async_setup_entry(hass, entry)

    assert entry.title == expected
    assert entry.unique_id == "12345678"


def _entry_in_setup(hass: HomeAssistant) -> MockConfigEntry:
    """Build an entry that Home Assistant is in the middle of setting up."""
    entry = MockConfigEntry(domain=DOMAIN, data=USER_INPUT, unique_id="12345678")
    entry.add_to_hass(hass)
    entry.mock_state(hass, ConfigEntryState.SETUP_IN_PROGRESS)
    return entry


async def _setup_with_failing_poll(
    hass: HomeAssistant, entry: MockConfigEntry, error: Exception
) -> bool:
    """Set the entry up with a real coordinator whose first poll raises."""
    token = current_entry.set(entry)
    try:
        with (
            patch(
                "custom_components.waterbeep.coordinator.WaterbeepClient.async_get_data",
                AsyncMock(side_effect=error),
            ),
            patch.object(
                hass.config_entries, "async_forward_entry_setups", AsyncMock()
            ),
        ):
            return await async_setup_entry(hass, entry)
    finally:
        current_entry.reset(token)


async def test_setup_survives_a_site_without_its_login_form(
    hass: HomeAssistant,
) -> None:
    """The entry loads with unavailable entities and keeps its poll schedule."""
    entry = _entry_in_setup(hass)

    assert await _setup_with_failing_poll(
        hass, entry, WaterbeepUnavailableError("no form")
    )

    coordinator = hass.data[DOMAIN][entry.entry_id]
    assert coordinator.last_update_success is False
    assert len(coordinator._unsub_schedule) == 2
    assert not hass.config_entries.flow.async_progress()
    coordinator.async_teardown_schedule()


async def test_setup_still_retries_soon_without_a_connection(
    hass: HomeAssistant,
) -> None:
    """A plain connection failure keeps Home Assistant's own quick retry."""
    entry = _entry_in_setup(hass)

    with pytest.raises(ConfigEntryNotReady):
        await _setup_with_failing_poll(
            hass, entry, WaterbeepConnectionError("no network")
        )
