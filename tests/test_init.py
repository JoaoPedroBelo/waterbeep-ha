"""Tests for setting up a Waterbeep config entry."""

from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.waterbeep import async_setup_entry
from custom_components.waterbeep.api import mask_user_code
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
