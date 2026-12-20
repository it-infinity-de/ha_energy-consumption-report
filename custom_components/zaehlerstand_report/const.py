"""Konstanten für den Zählerstand-Report."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "zaehlerstand_report"

# Zähler (optional, mindestens einer)
CONF_HEAT_SENSOR: Final = "heat_sensor"
CONF_WATER_SENSOR: Final = "water_sensor"
CONF_STROM_SENSOR: Final = "strom_sensor"
CONF_PV_SENSOR: Final = "pv_sensor"
CONF_EXPORT_SENSOR: Final = "export_sensor"

SENSOR_KEYS: Final = {
    "heat": CONF_HEAT_SENSOR,
    "water": CONF_WATER_SENSOR,
    "strom": CONF_STROM_SENSOR,
    "pv": CONF_PV_SENSOR,
    "ex": CONF_EXPORT_SENSOR,
}

# Bericht & Versand
CONF_NOTIFY_ENTITY: Final = "notify_entity"
CONF_INTERVALL: Final = "intervall"
CONF_UHRZEIT: Final = "uhrzeit"
CONF_START_DATUM: Final = "start_datum"
CONF_HAUS: Final = "haus"
CONF_FLAECHE: Final = "flaeche"
CONF_PERSONEN: Final = "personen"

INTERVALL_MONATE: Final = {"monat": 1, "quartal": 3, "halbjahr": 6, "jahr": 12}

# Abschnitte im Einrichtungsdialog. Jeder Schlüssel gehört zu genau einem Abschnitt.
SECTION_ZAEHLER: Final = "zaehler"
SECTION_BERICHT: Final = "bericht"
SECTION_WAERME: Final = "tarif_waerme"
SECTION_STROM: Final = "tarif_strom"
SECTION_WASSER: Final = "tarif_wasser"
SECTION_KLASSEN: Final = "klassen"

# Standardwerte (nur Beispiele, keine echten Tarife).
DEFAULTS: Final[dict[str, object]] = {
    CONF_INTERVALL: "quartal",
    CONF_UHRZEIT: "00:30:00",
    CONF_HAUS: "Mein Zuhause",
    CONF_FLAECHE: 130.0,
    CONF_PERSONEN: 2,
    "heat_ap": 15.0,
    "heat_fix": 400.0,
    "heat_abschlag": 150.0,
    "heat_anzahl": 11,
    "strom_ap": 32.0,
    "strom_gp": 150.0,
    "strom_abschlag": 90.0,
    "strom_anzahl": 12,
    "pv_einspeisung": 20,
    "wasser_preis": 6.0,
    "wasser_abschlag": 45.0,
    "wasser_anzahl": 11,
    # Heizspiegel 2026 (Fernwärme, Baujahr ab 2002, 80–150 m²)
    "heat_k1": 22.0,
    "heat_k2": 51.0,
    "heat_k3": 110.0,
    "heat_ref": 36.0,
    # Stromspiegel 2025 (Haus, 2 Personen, ohne elektrische Warmwasserbereitung)
    "strom_k1": 2200.0,
    "strom_k2": 2900.0,
    "strom_k3": 4000.0,
    "strom_ref": 2700.0,
    # Wasser um den BDEW-Schnitt von 122 l pro Person und Tag
    "wasser_k1": 92.0,
    "wasser_k2": 137.0,
    "wasser_k3": 185.0,
    "wasser_ref": 122.0,
}

ATTR_TEST: Final = "test"
ATTR_CONFIG_ENTRY_ID: Final = "config_entry_id"
SERVICE_SEND_REPORT: Final = "send_report"
