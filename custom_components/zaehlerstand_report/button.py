"""Button „Testbericht senden“."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import ReportEntity

if TYPE_CHECKING:
    from . import ReportConfigEntry

PARALLEL_UPDATES = 1

TEST_REPORT = ButtonEntityDescription(key="test_report", translation_key="test_report")


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ReportConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Button anlegen."""
    async_add_entities([TestReportButton(entry, TEST_REPORT)])


class TestReportButton(ReportEntity, ButtonEntity):
    """Testbericht mit Stichtag „jetzt“ versenden."""

    async def async_press(self) -> None:
        """Testbericht senden."""
        await self.runtime.async_run(test=True)
