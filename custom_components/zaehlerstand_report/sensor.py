"""Sensoren „Nächster Bericht“ und „Letzter Bericht“."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import ReportEntity

if TYPE_CHECKING:
    from . import ReportConfigEntry

PARALLEL_UPDATES = 0

NEXT_REPORT = SensorEntityDescription(
    key="next_report",
    translation_key="next_report",
    device_class=SensorDeviceClass.TIMESTAMP,
    entity_category=EntityCategory.DIAGNOSTIC,
)
LAST_REPORT = SensorEntityDescription(
    key="last_report",
    translation_key="last_report",
    device_class=SensorDeviceClass.TIMESTAMP,
    entity_category=EntityCategory.DIAGNOSTIC,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ReportConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Sensoren anlegen."""
    async_add_entities(
        [NextReportSensor(entry, NEXT_REPORT), LastReportSensor(entry, LAST_REPORT)]
    )


class NextReportSensor(ReportEntity, SensorEntity):
    """Zeitpunkt des nächsten geplanten Berichts."""

    _attr_should_poll = False

    @property
    def native_value(self) -> datetime:
        """Nächster Versand."""
        return self.runtime.next_run()

    async def async_added_to_hass(self) -> None:
        """Auf Änderungen hören."""
        await super().async_added_to_hass()
        self.async_on_remove(self.runtime.async_add_listener(self.async_write_ha_state))


class LastReportSensor(ReportEntity, RestoreSensor):
    """Zeitpunkt des letzten geplanten Berichts (Tests zählen nicht)."""

    _attr_should_poll = False

    @property
    def native_value(self) -> datetime | None:
        """Letzter Versand."""
        return self.runtime.last_report

    async def async_added_to_hass(self) -> None:
        """Letzten Wert wiederherstellen und auf Änderungen hören."""
        await super().async_added_to_hass()
        if self.runtime.last_report is None and (
            last := await self.async_get_last_sensor_data()
        ):
            value = last.native_value
            if isinstance(value, datetime):
                self.runtime.last_report = value
        self.async_on_remove(self.runtime.async_add_listener(self._update))

    @callback
    def _update(self) -> None:
        self.async_write_ha_state()
