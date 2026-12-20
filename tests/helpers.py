"""Hilfen: Testdaten und SMTP-Attrappe."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.components.recorder.models import StatisticMeanType
from homeassistant.components.recorder.statistics import async_import_statistics
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse

TZ = ZoneInfo("Europe/Berlin")

# Monatsverbräuche (Jan..Dez) als Muster je Zähler
PATTERN = {
    "sensor.heat": (
        "kWh",
        [1450, 1210, 980, 610, 320, 140, 95, 90, 210, 560, 980, 1390],
    ),
    "sensor.water": (
        "m³",
        [9.1, 8.4, 9.3, 9.0, 10.2, 11.5, 12.8, 12.1, 10.4, 9.6, 8.9, 9.4],
    ),
    "sensor.strom": (
        "kWh",
        [260, 230, 210, 170, 140, 120, 125, 130, 160, 200, 240, 270],
    ),
    "sensor.pv": ("kWh", [18, 35, 70, 105, 130, 140, 145, 125, 90, 55, 25, 14]),
    "sensor.ex": ("kWh", [3, 8, 20, 35, 45, 50, 52, 40, 25, 12, 4, 2]),
}
START = {
    "sensor.heat": 41250.0,
    "sensor.water": 812.4,
    "sensor.strom": 18230.0,
    "sensor.pv": 2310.0,
    "sensor.ex": 410.0,
}


def _month_iter(first: tuple[int, int], last: tuple[int, int]):
    y, m = first
    while (y, m) <= last:
        yield y, m
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def import_meter(
    hass: HomeAssistant,
    sid: str,
    now: datetime,
    first: tuple[int, int] = (2024, 12),
    factor: float = 1.0,
) -> float:
    """Stündliche Statistik am Monatsende anlegen; liefert den letzten Stand."""
    unit, pattern = PATTERN[sid]
    value = START[sid]
    rows: list[dict[str, Any]] = []
    for y, m in _month_iter(first, (now.year, now.month)):
        nxt = datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=TZ)
        hour = nxt - timedelta(hours=1)
        if hour + timedelta(hours=1) > now:  # laufender Monat: letzte volle Stunde
            hour = now.replace(minute=0, second=0, microsecond=0) - timedelta(hours=1)
            share = (now - datetime(y, m, 1, tzinfo=TZ)) / (
                nxt - datetime(y, m, 1, tzinfo=TZ)
            )
            if hour < datetime(y, m, 1, tzinfo=TZ):
                break
        else:
            share = 1.0
        if (y, m) != first:  # Startmonat liefert den Ausgangsstand
            value = round(value + pattern[m - 1] * factor * share, 3)
        # Zwei Stunden je Monat, damit die Monatsreduktion den letzten Wert nehmen muss
        rows.append(
            {
                "start": hour - timedelta(hours=5),
                "state": value - 0.5,
                "sum": value - 0.5,
            }
        )
        rows.append({"start": hour, "state": value, "sum": value})
    async_import_statistics(
        hass,
        {
            "mean_type": StatisticMeanType.NONE,
            "has_sum": True,
            "name": None,
            "source": "recorder",
            "statistic_id": sid,
            "unit_class": None,
            "unit_of_measurement": unit,
        },
        rows,
    )
    return value


def mock_smtp(hass: HomeAssistant) -> list[dict[str, Any]]:
    """smtp.send_message-Attrappe; sammelt die Aufrufe."""
    calls: list[dict[str, Any]] = []

    async def _handle(call: ServiceCall) -> None:
        calls.append({**call.data})

    hass.services.async_register(
        "smtp", "send_message", _handle, supports_response=SupportsResponse.NONE
    )
    return calls
