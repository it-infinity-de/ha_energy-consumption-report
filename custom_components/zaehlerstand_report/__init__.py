"""Zählerstand-Report: monatlicher bis jährlicher Verbrauchs- und Kostenbericht per HTML-Mail."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util

from . import calc
from .const import (
    CONF_HAUS,
    CONF_INTERVALL,
    CONF_START_DATUM,
    CONF_UHRZEIT,
    DOMAIN,
    INTERVALL_MONATE,
)
from .report import (
    Report,
    Templates,
    async_build_report,
    async_send_report,
    load_templates,
)
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.BUTTON, Platform.SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type ReportConfigEntry = ConfigEntry[ReportRuntime]


def parse_time(value: str) -> tuple[int, int, int]:
    """„HH:MM[:SS]“ in Stunde, Minute, Sekunde zerlegen."""
    parts = [int(p) for p in value.split(":")]
    parts += [0] * (3 - len(parts))
    return parts[0], parts[1], parts[2]


class ReportRuntime:
    """Laufzeitdaten eines Eintrags: Zeitplan, Vorlagen, Versand."""

    def __init__(
        self, hass: HomeAssistant, entry: ReportConfigEntry, templates: Templates
    ) -> None:
        """Initialisieren."""
        self.hass = hass
        self.entry = entry
        self.templates = templates
        self.last_report: datetime | None = None
        self._listeners: list[Callable[[], None]] = []

    @property
    def options(self) -> dict[str, Any]:
        """Aktuelle Einstellungen."""
        return dict(self.entry.options)

    @property
    def months(self) -> int:
        """Berichtsintervall in Monaten."""
        return INTERVALL_MONATE[self.options[CONF_INTERVALL]]

    @property
    def time(self) -> tuple[int, int, int]:
        """Versandzeit."""
        return parse_time(self.options[CONF_UHRZEIT])

    @property
    def device_info(self) -> DeviceInfo:
        """Gerät, an dem die Entitäten hängen."""
        return DeviceInfo(
            identifiers={(DOMAIN, self.entry.entry_id)},
            name=self.options[CONF_HAUS],
            manufacturer="Infinity IT",
            model="Zählerstand-Report",
            entry_type=DeviceEntryType.SERVICE,
        )

    def next_run(self, now: datetime | None = None) -> datetime:
        """Nächster geplanter Versand."""
        h, m, s = self.time
        return calc.next_run(
            dt_util.as_local(now or dt_util.now()),
            self.months,
            h,
            m,
            s,
            self.options.get(CONF_START_DATUM),
        )

    @callback
    def async_add_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Entität über Änderungen informieren."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def _notify(self) -> None:
        for update in list(self._listeners):
            update()

    async def async_run(self, *, test: bool, now: datetime | None = None) -> Report:
        """Report erstellen und versenden."""
        report = await async_build_report(
            self.hass, self.options, self.templates, test=test, now=now
        )
        await async_send_report(self.hass, self.options, report)
        if not test:
            self.last_report = dt_util.now()
        self._notify()
        return report

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Täglichen Zeitplan starten; versendet wird nur an fälligen Tagen."""
        h, m, s = self.time

        async def _fire(now: datetime) -> None:
            now = dt_util.as_local(now)
            if calc.is_due(now, self.months, self.options.get(CONF_START_DATUM)):
                try:
                    await self.async_run(test=False, now=now)
                except HomeAssistantError as err:
                    _LOGGER.error(
                        "Zählerstand-Report konnte nicht versendet werden: %s", err
                    )
            self._notify()

        return async_track_time_change(self.hass, _fire, hour=h, minute=m, second=s)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Aktion registrieren."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ReportConfigEntry) -> bool:
    """Eintrag einrichten."""
    templates = await hass.async_add_executor_job(load_templates)
    runtime = ReportRuntime(hass, entry, templates)
    entry.runtime_data = runtime
    entry.async_on_unload(runtime.async_start())
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ReportConfigEntry) -> bool:
    """Eintrag entladen."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
