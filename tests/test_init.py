"""Einrichtung, Optionen, Entitäten und Fehlerfälle."""

from __future__ import annotations

from datetime import datetime

import pytest
from freezegun.api import FrozenDateTimeFactory
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.components.recorder.common import (
    async_wait_recording_done,
)

from custom_components.zaehlerstand_report import calc
from custom_components.zaehlerstand_report.const import DEFAULTS, DOMAIN

from .helpers import TZ, import_meter, mock_smtp

NOW = datetime(2026, 11, 15, 10, 23, tzinfo=TZ)


def _sections(**over) -> dict:
    """Formulardaten wie aus der Oberfläche (mit Abschnitten)."""
    d = {
        **DEFAULTS,
        "notify_entity": "notify.mail",
        "strom_sensor": "sensor.strom",
        **over,
    }
    from custom_components.zaehlerstand_report.config_flow import _LAYOUT

    return {
        name: {k: d[k] for k in fields if k in d}
        for name, (_, fields) in _LAYOUT.items()
    }


@pytest.fixture
async def entry(hass: HomeAssistant, freezer: FrozenDateTimeFactory) -> MockConfigEntry:
    """Eingerichteter Eintrag mit Strom-Zähler."""
    await hass.config.async_set_time_zone("Europe/Berlin")
    freezer.move_to(NOW)
    hass.states.async_set("sensor.strom", str(import_meter(hass, "sensor.strom", NOW)))
    await async_wait_recording_done(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Haus <Test> & Co",
        options={
            **DEFAULTS,
            "notify_entity": "notify.mail",
            "strom_sensor": "sensor.strom",
            "haus": "Haus <Test> & Co",
        },  # fmt: skip
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_config_flow(hass: HomeAssistant) -> None:
    """Einrichtung mit Abschnitten; ohne Zähler kommt ein Fehler."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    bad = _sections()
    bad["zaehler"] = {}
    result = await hass.config_entries.flow.async_configure(result["flow_id"], bad)
    assert result["errors"] == {"base": "no_sensor"}

    bad = _sections(heat_k1=60.0)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], bad)
    assert result["errors"] == {"base": "classes_order"}

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], _sections(haus="Haus Griedel", start_datum="2027-01-01")
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Haus Griedel"
    assert result["options"]["strom_sensor"] == "sensor.strom"
    assert result["options"]["start_datum"] == "2027-01-01"
    assert "heat_sensor" not in result["options"]


async def test_options_flow(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Optionen ändern Titel und Werte; geleerte Zähler verschwinden."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    data = _sections(haus="Neu", water_sensor="sensor.water", intervall="monat")
    del data["zaehler"][
        "strom_sensor"
    ]  # geleertes Feld schickt die Oberfläche nicht mit
    result = await hass.config_entries.options.async_configure(result["flow_id"], data)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.title == "Neu"
    assert entry.options["intervall"] == "monat"
    assert "strom_sensor" not in entry.options
    assert entry.state is ConfigEntryState.LOADED


async def test_entities_and_button(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Button sendet einen Test, Sensoren zeigen den Zeitplan; HTML wird escaped."""
    calls = mock_smtp(hass)
    reg = er.async_get(hass)
    nxt = reg.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_next_report")
    last = reg.async_get_entity_id("sensor", DOMAIN, f"{entry.entry_id}_last_report")
    button = reg.async_get_entity_id("button", DOMAIN, f"{entry.entry_id}_test_report")
    assert hass.states.get(nxt).state == "2026-12-31T23:30:00+00:00"
    assert hass.states.get(last).state == "unknown"
    await hass.services.async_call(
        "button", "press", {"entity_id": button}, blocking=True
    )
    assert len(calls) == 1
    assert calls[0]["title"].startswith(
        "TEST: Zählerstände & Verbrauch Q4 2026 – Haus <Test> & Co"
    )
    assert "Haus &lt;Test&gt; &amp; Co" in calls[0]["html"]
    assert "<Test>" not in calls[0]["html"]
    assert hass.states.get(last).state == "unknown"  # Tests zählen nicht als Bericht


async def test_service_response(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Die Aktion liefert Titel, Text, HTML und Rohdaten zurück."""
    mock_smtp(hass)
    resp = await hass.services.async_call(
        DOMAIN, "send_report", {"config_entry_id": entry.entry_id, "test": False},
        blocking=True, return_response=True,
    )  # fmt: skip
    assert resp["title"].startswith("Zählerstände & Verbrauch Q4 2026")
    assert resp["data"]["d"]["n"] == 11  # Stichtag heute 0 Uhr -> Vortag im November
    assert resp["data"]["d"]["strom"]["ytd"] > 0


async def test_errors(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Ohne SMTP-Aktion und bei unbekanntem Eintrag gibt es verständliche Fehler."""
    with pytest.raises(HomeAssistantError) as err:
        await hass.services.async_call(
            DOMAIN, "send_report", {"config_entry_id": entry.entry_id}, blocking=True
        )
    assert err.value.translation_key == "smtp_missing"
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, "send_report", {"config_entry_id": "gibtsnicht"}, blocking=True
        )


def test_next_run() -> None:
    """Zeitplan: Intervall und Startdatum."""
    now = datetime(2026, 11, 15, 10, 0, tzinfo=TZ)
    assert calc.next_run(now, 3, 0, 30, 0, None) == datetime(
        2027, 1, 1, 0, 30, tzinfo=TZ
    )
    assert calc.next_run(now, 1, 0, 30, 0, None) == datetime(
        2026, 12, 1, 0, 30, tzinfo=TZ
    )
    assert calc.next_run(now, 6, 0, 30, 0, "2027-02-01") == datetime(
        2027, 7, 1, 0, 30, tzinfo=TZ
    )
    first = datetime(2026, 10, 1, 0, 15, tzinfo=TZ)
    assert calc.next_run(first, 3, 0, 30, 0, None) == datetime(
        2026, 10, 1, 0, 30, tzinfo=TZ
    )
    assert calc.is_due(datetime(2026, 4, 1, 0, 30, tzinfo=TZ), 3, None)
    assert not calc.is_due(datetime(2026, 4, 1, 0, 30, tzinfo=TZ), 6, None)
    assert not calc.is_due(datetime(2026, 4, 1, 0, 30, tzinfo=TZ), 3, "2026-04-02")
