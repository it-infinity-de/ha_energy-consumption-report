"""Einrichtungs- und Optionsdialog."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers.selector import (
    DateSelector,
    EntityFilterSelectorConfig,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TimeSelector,
)

from .const import (
    CONF_EXPORT_SENSOR,
    CONF_FLAECHE,
    CONF_HAUS,
    CONF_HEAT_SENSOR,
    CONF_INTERVALL,
    CONF_NOTIFY_ENTITY,
    CONF_PERSONEN,
    CONF_PV_SENSOR,
    CONF_START_DATUM,
    CONF_STROM_SENSOR,
    CONF_UHRZEIT,
    CONF_WATER_SENSOR,
    DEFAULTS,
    DOMAIN,
    INTERVALL_MONATE,
    SECTION_BERICHT,
    SECTION_KLASSEN,
    SECTION_STROM,
    SECTION_WAERME,
    SECTION_WASSER,
    SECTION_ZAEHLER,
    SENSOR_KEYS,
)


def _meter(device_class: str) -> EntitySelector:
    return EntitySelector(
        EntitySelectorConfig(
            filter=EntityFilterSelectorConfig(
                domain="sensor", device_class=device_class
            )
        )
    )


def _num(
    lo: float, hi: float, step: float | str = 0.01, unit: str | None = None,
    mode: NumberSelectorMode = NumberSelectorMode.BOX,
) -> NumberSelector:  # fmt: skip
    cfg = NumberSelectorConfig(min=lo, max=hi, step=step, mode=mode)
    if unit:
        cfg["unit_of_measurement"] = unit
    return NumberSelector(cfg)


# Optionale Felder ohne Standardwert (dürfen leer bleiben)
_OPTIONAL = {
    CONF_HEAT_SENSOR, CONF_WATER_SENSOR, CONF_STROM_SENSOR,
    CONF_PV_SENSOR, CONF_EXPORT_SENSOR, CONF_START_DATUM,
}  # fmt: skip

# Abschnitt -> (eingeklappt, {Schlüssel: Selector})
_LAYOUT: dict[str, tuple[bool, dict[str, Any]]] = {
    SECTION_ZAEHLER: (
        False,
        {
            CONF_HEAT_SENSOR: _meter("energy"),
            CONF_WATER_SENSOR: _meter("water"),
            CONF_STROM_SENSOR: _meter("energy"),
            CONF_PV_SENSOR: _meter("energy"),
            CONF_EXPORT_SENSOR: _meter("energy"),
        },
    ),
    SECTION_BERICHT: (
        False,
        {
            CONF_NOTIFY_ENTITY: EntitySelector(
                EntitySelectorConfig(domain="notify", integration="smtp")
            ),
            CONF_INTERVALL: SelectSelector(
                SelectSelectorConfig(
                    options=list(INTERVALL_MONATE),
                    mode=SelectSelectorMode.DROPDOWN,
                    translation_key=CONF_INTERVALL,
                )
            ),
            CONF_UHRZEIT: TimeSelector(),
            CONF_START_DATUM: DateSelector(),
            CONF_HAUS: TextSelector(),
            CONF_FLAECHE: _num(10, 2000, unit="m²"),
            CONF_PERSONEN: _num(1, 12, step=1),
        },
    ),
    SECTION_WAERME: (
        True,
        {
            "heat_ap": _num(0, 100, unit="ct/kWh"),
            "heat_fix": _num(0, 5000, unit="€/Jahr"),
            "heat_abschlag": _num(0, 2000, unit="€"),
            "heat_anzahl": _num(0, 12, step=1),
        },
    ),
    SECTION_STROM: (
        True,
        {
            "strom_ap": _num(0, 100, unit="ct/kWh"),
            "strom_gp": _num(0, 2000, unit="€/Jahr"),
            "strom_abschlag": _num(0, 2000, unit="€"),
            "strom_anzahl": _num(0, 12, step=1),
            "pv_einspeisung": _num(
                0, 100, step=1, unit="%", mode=NumberSelectorMode.SLIDER
            ),
        },
    ),
    SECTION_WASSER: (
        True,
        {
            "wasser_preis": _num(0, 50, unit="€/m³"),
            "wasser_abschlag": _num(0, 2000, unit="€"),
            "wasser_anzahl": _num(0, 12, step=1),
        },
    ),
    SECTION_KLASSEN: (
        True,
        {
            **{
                f"heat_{s}": _num(0, 500, unit="kWh/m²·a")
                for s in ("k1", "k2", "k3", "ref")
            },
            **{
                f"strom_{s}": _num(0, 20000, unit="kWh/a")
                for s in ("k1", "k2", "k3", "ref")
            },
            **{
                f"wasser_{s}": _num(0, 500, unit="l/Person·Tag")
                for s in ("k1", "k2", "k3", "ref")
            },
        },
    ),
}


def build_schema(values: Mapping[str, Any]) -> vol.Schema:
    """Formular mit Abschnitten; ``values`` sind die aktuellen bzw. Standardwerte."""
    schema: dict[Any, Any] = {}
    for name, (collapsed, fields) in _LAYOUT.items():
        inner: dict[Any, Any] = {}
        for key, selector in fields.items():
            if key in _OPTIONAL:
                marker = vol.Optional(
                    key, description={"suggested_value": values.get(key)}
                )
            elif key in values:
                marker = vol.Required(key, default=values[key])
            else:
                marker = vol.Required(key)
            inner[marker] = selector
        schema[vol.Required(name)] = section(
            vol.Schema(inner), {"collapsed": collapsed}
        )
    return vol.Schema(schema)


def flatten(user_input: Mapping[str, Any]) -> dict[str, Any]:
    """Abschnitte zu einem flachen Options-Dict zusammenführen, leere Felder entfernen."""
    flat: dict[str, Any] = {}
    for name in _LAYOUT:
        for key, value in user_input.get(name, {}).items():
            if value not in (None, ""):
                flat[key] = value
    return flat


def validate(options: Mapping[str, Any]) -> dict[str, str]:
    """Eingaben prüfen; liefert Fehler für das Formular."""
    errors: dict[str, str] = {}
    if not any(options.get(key) for key in SENSOR_KEYS.values()):
        errors["base"] = "no_sensor"
    elif any(
        not options[f"{m}_k1"] < options[f"{m}_k2"] < options[f"{m}_k3"]
        for m in ("heat", "strom", "wasser")
    ):
        errors["base"] = "classes_order"
    return errors


class ZaehlerstandReportConfigFlow(ConfigFlow, domain=DOMAIN):
    """Einrichtung über die Oberfläche."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Zähler, Versand und Tarife abfragen."""
        errors: dict[str, str] = {}
        values: dict[str, Any] = dict(DEFAULTS)
        if user_input is not None:
            options = flatten(user_input)
            values = options
            if not (errors := validate(options)):
                return self.async_create_entry(
                    title=options[CONF_HAUS], data={}, options=options
                )
        return self.async_show_form(
            step_id="user", data_schema=build_schema(values), errors=errors
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> ZaehlerstandReportOptionsFlow:
        """Optionsdialog."""
        return ZaehlerstandReportOptionsFlow()


class ZaehlerstandReportOptionsFlow(OptionsFlowWithReload):
    """Einstellungen ändern; der Eintrag wird danach neu geladen."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Alle Einstellungen in einem Formular."""
        errors: dict[str, str] = {}
        values: dict[str, Any] = {**DEFAULTS, **self.config_entry.options}
        if user_input is not None:
            options = flatten(user_input)
            values = options
            if not (errors := validate(options)):
                self.hass.config_entries.async_update_entry(
                    self.config_entry, title=options[CONF_HAUS]
                )
                return self.async_create_entry(data=options)
        return self.async_show_form(
            step_id="init", data_schema=build_schema(values), errors=errors
        )
