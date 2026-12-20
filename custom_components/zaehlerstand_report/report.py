"""Report erstellen und per SMTP versenden."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import jinja2
from homeassistant.components.recorder import get_instance
from homeassistant.components.recorder.statistics import statistics_during_period
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from . import calc
from .const import (
    CONF_FLAECHE,
    CONF_HAUS,
    CONF_INTERVALL,
    CONF_NOTIFY_ENTITY,
    CONF_PERSONEN,
    DOMAIN,
    INTERVALL_MONATE,
    SENSOR_KEYS,
)

_LOGGER = logging.getLogger(__name__)

_TEMPLATE_DIR = Path(__file__).parent / "templates"


@dataclass(frozen=True, slots=True)
class Templates:
    """Kompilierte Vorlagen für Mail-Text und HTML."""

    html: jinja2.Template
    message: jinja2.Template


def load_templates() -> Templates:
    """Vorlagen laden. Liest Dateien, daher im Executor aufrufen."""
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(_TEMPLATE_DIR),
        undefined=jinja2.StrictUndefined,
        autoescape=False,  # HTML wird gezielt escaped (Bezeichnung)
    )
    return Templates(
        html=env.get_template("report.html.j2"),
        message=env.get_template("message.txt.j2"),
    )


@dataclass(frozen=True, slots=True)
class Report:
    """Fertiger Report."""

    title: str
    message: str
    html: str
    data: dict[str, Any]


def _sensors(options: dict[str, Any]) -> dict[str, str | None]:
    return {key: options.get(conf) or None for key, conf in SENSOR_KEYS.items()}


async def _fetch_values(
    hass: HomeAssistant, ids: list[str], year: int, now: datetime
) -> dict[str, dict[str, float]]:
    """Monatsstände (state) aus der Langzeitstatistik ab Dezember des Vorvorjahres."""
    tz = dt_util.get_default_time_zone()
    start = datetime(year - 2, 12, 1, tzinfo=tz)
    end = now + timedelta(hours=1)
    stats = await get_instance(hass).async_add_executor_job(
        statistics_during_period,
        hass,
        dt_util.as_utc(start),
        dt_util.as_utc(end),
        set(ids),
        "month",
        None,
        {"state"},
    )
    values: dict[str, dict[str, float]] = {}
    for sid in ids:
        rows: dict[str, float] = {}
        for row in stats.get(sid, []):
            state = row.get("state")
            if state is None:
                continue
            start_ts = row["start"]
            started = (
                dt_util.utc_from_timestamp(start_ts)
                if isinstance(start_ts, (int, float))
                else start_ts
            )
            rows.setdefault(dt_util.as_local(started).strftime("%Y-%m"), float(state))
        values[sid] = rows
    return values


def _current(hass: HomeAssistant, sid: str) -> float | None:
    state = hass.states.get(sid)
    if state is None:
        return None
    try:
        return float(state.state)
    except ValueError:
        return None


async def async_build_report(
    hass: HomeAssistant,
    options: dict[str, Any],
    templates: Templates,
    *,
    test: bool,
    now: datetime | None = None,
) -> Report:
    """Report für den Stichtag berechnen und rendern."""
    now = dt_util.as_local(now or dt_util.now())
    months = INTERVALL_MONATE[options[CONF_INTERVALL]]
    sensors = _sensors(options)
    ids = [sid for sid in sensors.values() if sid]
    if not ids:
        raise HomeAssistantError(translation_domain=DOMAIN, translation_key="no_sensor")

    values = await _fetch_values(hass, ids, calc.report_year(now, test), now)
    current = {sid: _current(hass, sid) for sid in ids}
    st = calc.stichtag(now, months, test)
    d = calc.build_d(st, sensors, values, current)
    k = calc.build_k(d, options)
    ann = d["n"] == 12 and not d["teil"]
    zeitraum = calc.zeitraum(months, d["n"])
    titel = (
        f"Zählerstände & Jahresverbrauch {d['Y']}"
        if ann
        else f"Zählerstände & Verbrauch {zeitraum} {d['Y']}"
    )
    haus = options[CONF_HAUS]

    def fl(key: str) -> float:
        return float(options[key])

    ctx: dict[str, Any] = {
        "d": d,
        "k": k,
        "ann": ann,
        "zeitraum": zeitraum,
        "titel": titel,
        "haus": haus,
        "test_mode": test,
        "flaeche": fl(CONF_FLAECHE),
        "personen": fl(CONF_PERSONEN),
        **{
            key: fl(key)
            for key in (
                "heat_ap",
                "heat_fix",
                "heat_abschlag",
                "heat_anzahl",
                "strom_ap",
                "strom_gp",
                "strom_abschlag",
                "strom_anzahl",
                "pv_einspeisung",
                "wasser_preis",
                "wasser_abschlag",
                "wasser_anzahl",
            )
        },  # fmt: skip
        "heat_k": [fl(f"heat_{s}") for s in ("k1", "k2", "k3", "ref")],
        "strom_k": [fl(f"strom_{s}") for s in ("k1", "k2", "k3", "ref")],
        "wasser_k": [fl(f"wasser_{s}") for s in ("k1", "k2", "k3", "ref")],
    }
    return Report(
        title=("TEST: " if test else "") + f"{titel} – {haus}",
        message=templates.message.render(ctx),
        html=templates.html.render(ctx),
        data={"d": d, "k": k},
    )


async def async_send_report(
    hass: HomeAssistant, options: dict[str, Any], report: Report
) -> None:
    """Report über die notify-Entität der SMTP-Integration versenden."""
    entity_id = options[CONF_NOTIFY_ENTITY]
    if not hass.services.has_service("smtp", "send_message"):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="smtp_missing"
        )
    try:
        await hass.services.async_call(
            "smtp",
            "send_message",
            {"title": report.title, "message": report.message, "html": report.html},
            target={ATTR_ENTITY_ID: entity_id},
            blocking=True,
        )
    except HomeAssistantError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN,
            translation_key="send_failed",
            translation_placeholders={"error": str(err)},
        ) from err
    _LOGGER.debug("Report „%s“ über %s versendet", report.title, entity_id)
