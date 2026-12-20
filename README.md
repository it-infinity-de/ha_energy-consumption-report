# Zählerstand-Report für Home Assistant

[![Im Marketplace öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=it-infinity-de&repository=ha_energy-consumption-report&category=integration)

Erstellt monatlich, quartalsweise, halbjährlich oder jährlich einen Bericht mit den Zählerständen für **Wärme, Wasser, Strom und PV/Balkonkraftwerk** und verschickt ihn als HTML-Mail über die SMTP-Integration.

Der Bericht enthält:

- Zählerstände und Verbrauch im Zeitraum
- eine Jahresprognose (die restlichen Monate werden aus den Vorjahresmonaten übernommen)
- Kosten mit Abschlägen und voraussichtlichem Guthaben bzw. Nachzahlung
- Eigenverbrauchsquote und Autarkiegrad der PV-Anlage
- einen Vergleich mit Heizspiegel, Stromspiegel und BDEW-Wasserverbrauch
- Monatsdiagramme

Am 1. Januar kommt ein Jahresbericht ohne Prognose.

![Beispiel-Mail](docs/beispiel-mail.png)

## Voraussetzungen

- **Home Assistant 2026.8 oder neuer**, denn erst ab dieser Version gibt es `smtp.send_message` mit HTML
- **SMTP-Integration** mit mindestens einem Empfänger, eingerichtet unter *Einstellungen → Geräte & Dienste*
- **Gesamtzähler-Sensoren** mit Langzeitstatistik, also `state_class` `total` oder `total_increasing`
  - Wärme, Strom und PV in kWh (`device_class: energy`)
  - Wasser in m³ (`device_class: water`)

Jeder Zähler ist optional, mindestens einer muss gesetzt sein.

## Installation

### Über den Marketplace (ab Home Assistant 2026.11)

1. Den Knopf oben anklicken oder unter *Einstellungen → Marketplace → Über Link hinzufügen* die Adresse dieses Repositorys eintragen.
2. *Zählerstand-Report* installieren.
3. Unter *Einstellungen → Geräte & Dienste → Integration hinzufügen* nach **Zählerstand-Report** suchen.

### Manuell

Den Ordner `custom_components/zaehlerstand_report` in den `config/custom_components`-Ordner kopieren und Home Assistant neu starten.

## Einrichtung

Der Einrichtungsdialog ist in diese Abschnitte aufgeteilt:

- **Zähler**
- **Bericht & Versand**: SMTP-Empfänger, Intervall, Versandzeit, Startdatum, Bezeichnung, Wohnfläche, Personen
- **Tarif & Abschlag** für Wärme, Strom und Wasser
- **Vergleichsklassen**

Später ändern: *Zählerstand-Report → Konfigurieren*. Die Änderungen gelten ab dem nächsten Bericht.

Alle Preise sind Bruttopreise. Die Standardwerte sind nur Beispiele.

## Entitäten und Aktion

| Entität | Zweck |
|---|---|
| Button **Testbericht senden** | Bericht sofort senden. Stichtag ist „jetzt“, der Betreff beginnt mit `TEST:` |
| Sensor **Nächster Bericht** | Zeitpunkt des nächsten geplanten Versands |
| Sensor **Letzter Bericht** | Zeitpunkt des letzten geplanten Versands (Tests zählen nicht) |

Die Aktion `zaehlerstand_report.send_report` sendet den Bericht aus Automationen oder Skripten:

```yaml
action: zaehlerstand_report.send_report
data:
  config_entry_id: 01J...      # Eintrag des Reports
  test: false                  # false: Stichtag heute 0 Uhr wie beim geplanten Versand
response_variable: report      # optional: title, message, html und Rohdaten
```

## Einschränkungen

- Ein Tarifwechsel im laufenden Jahr wird nicht anteilig gerechnet.
- Ohne Vorjahresdaten ist die Prognose im ersten Jahr zu niedrig.
- Zähler, die zurückgesetzt werden (z. B. Tageszähler), liefern negative Monatswerte. Gebraucht wird der absolute Zählerstand.

## Entwicklung

```bash
pip install -r requirements_test.txt
pytest
```

Die Tests brauchen Python 3.14 und laufen gegen das aktuelle Home Assistant aus `pytest-homeassistant-custom-component`.

## Lizenz

MIT, © Infinity IT
